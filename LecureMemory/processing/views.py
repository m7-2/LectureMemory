import logging
import shutil
import tempfile
from pathlib import Path
from threading import Thread

from django.shortcuts import (
    render,
    redirect,
    get_object_or_404
)
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.core.files.base import ContentFile
from django.views.decorators.http import require_POST, require_GET
from django.db import transaction, close_old_connections
from django.db.models import Q
from django.http import JsonResponse, FileResponse
from django.views.decorators.cache import never_cache
from accounts.permissions import is_admin

from lectures.models import Lecture
from .models import ProcessingJob

from .ai_services import (
    extract_pdf_text,
    extract_audio,
    transcribe_audio,
    analyze_lecture,
    generate_enhanced_pdf,
)


logger = logging.getLogger(__name__)


# ==========================================
# Background Processing
# ==========================================

def copy_to_local(field_file, destination):

    with field_file.storage.open(field_file.name, "rb") as source:

        with destination.open("wb") as target:

            shutil.copyfileobj(
                source,
                target,
                length=1024 * 1024
            )

    return str(destination)


def process_lecture_background(job_id):

    close_old_connections()

    job = None
    lecture = None
    stage = 'Initialization'

    try:

        job = ProcessingJob.objects.select_related(
            'lecture'
        ).get(pk=job_id)

        lecture = job.lecture

        has_pdf = bool(lecture.pdf_file)
        has_video = bool(lecture.video_file)

        with tempfile.TemporaryDirectory() as workspace:

            temp_dir = Path(workspace)

            # Stage 1: Extract PDF text

            stage = 'PDF extraction'

            original_pdf_path = None

            if has_pdf:

                original_pdf_path = copy_to_local(
                    lecture.pdf_file,
                    temp_dir / "lecture.pdf"
                )

                job.extracted_text = extract_pdf_text(
                    original_pdf_path
                )

            else:

                job.extracted_text = ''

            job.progress = 25

            job.status = (
                'transcribing' if has_video else 'analyzing'
            )

            job.save()

            # Stage 2: Transcribe video

            stage = 'Video transcription'

            if has_video:

                extension = (
                    Path(lecture.video_file.name).suffix
                    or ".mp4"
                )

                video_path = copy_to_local(
                    lecture.video_file,
                    temp_dir / f"lecture{extension}"
                )

                audio_path = temp_dir / "lecture.mp3"

                extract_audio(
                    video_path,
                    audio_path
                )

                job.transcript = transcribe_audio(
                    audio_path
                )

            else:

                job.transcript = ''

            job.progress = 50
            job.status = 'analyzing'
            job.save()

            # Validate extracted content

            stage = 'Content validation'

            if (
                not job.extracted_text.strip()
                and not job.transcript.strip()
            ):

                raise ValueError(
                    'No readable lecture content was found.'
                )

            # Stage 3: AI analysis

            stage = 'AI analysis'

            analysis = analyze_lecture(
                job.extracted_text,
                job.transcript
            )

            job.analysis_result = {
                'content': analysis
            }

            job.progress = 75
            job.status = 'generating'
            job.save()

            # Stage 4: Generate enhanced PDF

            stage = 'Enhanced PDF generation'

            pdf_data = generate_enhanced_pdf(
                original_pdf_path,
                analysis
            )

            job.enhanced_pdf.save(
                f"lecture_{lecture.pk}_enhanced.pdf",
                ContentFile(pdf_data),
                save=False
            )

            with transaction.atomic():

                job.mark_completed()

                lecture.status = 'completed'

                lecture.save(
                    update_fields=['status', 'updated_at']
                )

            logger.info(
                "Processing completed for job %s",
                job_id
            )

    except Exception:

        logger.exception(
            "Processing failed for job %s at %s",
            job_id,
            stage
        )

        if job is not None and lecture is not None:

            try:

                with transaction.atomic():

                    job.mark_failed(
                        f"Processing failed during: {stage}."
                    )

                    lecture.status = 'failed'

                    lecture.save(
                        update_fields=['status', 'updated_at']
                    )

            except Exception:

                logger.exception(
                    "Could not update failed job %s",
                    job_id
                )

    finally:

        close_old_connections()


# ==========================================
# Launch Background Thread
# ==========================================

def launch_background_processing(job_id):

    try:

        worker = Thread(
            target=process_lecture_background,
            args=(job_id,),
            daemon=True,
            name=f"lecture-processing-{job_id}"
        )

        worker.start()

    except Exception:

        logger.exception(
            "Could not start background job %s",
            job_id
        )

        with transaction.atomic():

            job = ProcessingJob.objects.select_related(
                'lecture'
            ).get(pk=job_id)

            job.mark_failed(
                'Could not start background processing.'
            )

            lecture = job.lecture

            lecture.status = 'failed'

            lecture.save(
                update_fields=['status', 'updated_at']
            )


# ==========================================
# Processing List
# ==========================================

@login_required
def processing_list(request):

    jobs = ProcessingJob.objects.filter(
        lecture__user=request.user
    ).select_related(
        'lecture',
        'lecture__subject'
    ).order_by('-created_at', '-pk')

    return render(
        request,
        'processing/processing_list.html',
        {'jobs': jobs}
    )


# ==========================================
# Start Processing
# ==========================================

@login_required
@require_POST
def start_processing(request, lecture_id):

    lecture = get_object_or_404(
        Lecture,
        id=lecture_id,
        user=request.user
    )

    has_pdf = bool(lecture.pdf_file)
    has_video = bool(lecture.video_file)

    if not has_pdf and not has_video:

        messages.error(
            request,
            'Please upload at least one PDF or video file.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    job, created = ProcessingJob.objects.get_or_create(
        lecture=lecture
    )

    with transaction.atomic():

        updated = ProcessingJob.objects.filter(
            pk=job.pk,
            status__in=['pending', 'failed']
        ).update(
            status='extracting',
            progress=5,
            error_message=''
        )

        if not updated:

            messages.info(
                request,
                'A processing job already exists.'
            )

            return redirect(
                'processing:processing_detail',
                pk=job.pk
            )

        job.refresh_from_db()

        lecture.status = 'processing'

        lecture.save(
            update_fields=['status', 'updated_at']
        )

        job.completed_at = None
        job.extracted_text = ''
        job.transcript = ''
        job.analysis_result = {}

        job.mark_started()

        # Start the thread after the database commit

        transaction.on_commit(
            lambda job_id=job.pk:
                launch_background_processing(job_id)
        )

    messages.info(
        request,
        'Lecture processing has started in the background.'
    )

    return redirect(
        'processing:processing_detail',
        pk=job.pk
    )


# ==========================================
# Processing Status API
# ==========================================

@login_required
@require_GET
def processing_status(request, pk):

    job = get_object_or_404(
        ProcessingJob,
        pk=pk,
        lecture__user=request.user
    )

    response = JsonResponse({

        'id': job.pk,

        'status': job.status,

        'status_display': job.get_status_display(),

        'progress': job.progress,

        'error_message': job.error_message,

        'is_finished': job.status in [
            'completed',
            'failed'
        ],

    })

    response['Cache-Control'] = 'no-store'

    return response


# ==========================================
# Processing Details + Navigation
# ==========================================

@login_required
def processing_detail(request, pk):

    jobs = ProcessingJob.objects.filter(
        lecture__user=request.user
    ).select_related(
        'lecture',
        'lecture__subject'
    )

    job = get_object_or_404(
        jobs,
        pk=pk
    )

    previous_job = jobs.filter(
        Q(created_at__gt=job.created_at) |
        Q(created_at=job.created_at, pk__gt=job.pk)
    ).order_by(
        'created_at',
        'pk'
    ).first()

    next_job = jobs.filter(
        Q(created_at__lt=job.created_at) |
        Q(created_at=job.created_at, pk__lt=job.pk)
    ).order_by(
        '-created_at',
        '-pk'
    ).first()

    return render(
        request,
        'processing/processing_detail.html',
        {
            'job': job,
            'previous_job': previous_job,
            'next_job': next_job,
        }
    )


# ==========================================
# Delete Processing Job
# ==========================================

@login_required
@require_POST
def processing_delete(request, pk):

    with transaction.atomic():

        job = get_object_or_404(
            ProcessingJob.objects.select_for_update(),
            pk=pk,
            lecture__user=request.user
        )

        if job.status not in [
            'pending',
            'completed',
            'failed'
        ]:

            messages.warning(
                request,
                'Cannot delete a job while processing.'
            )

            return redirect(
                'processing:processing_list'
            )

        lecture = job.lecture

        storage = job.enhanced_pdf.storage

        file_name = job.enhanced_pdf.name

        job.delete()

        lecture.status = 'pending'

        lecture.save(
            update_fields=['status', 'updated_at']
        )

        if file_name:

            def delete_generated_file():

                try:

                    storage.delete(file_name)

                except Exception:

                    logger.exception(
                        "Could not delete enhanced PDF: %s",
                        file_name
                    )

            transaction.on_commit(
                delete_generated_file
            )

    messages.success(
        request,
        'Processing job deleted successfully.'
    )

    return redirect(
        'processing:processing_list'
    )


# ==========================================
# Download Protected Enhanced PDF
# ==========================================

@login_required
@require_GET
@never_cache
def download_enhanced_pdf(request, pk):

    jobs = ProcessingJob.objects.filter(
        status='completed'
    )

    if not is_admin(request.user):

        jobs = jobs.filter(
            lecture__user=request.user
        )

    job = get_object_or_404(
        jobs,
        pk=pk
    )

    if not job.enhanced_pdf:

        messages.warning(
            request,
            'Enhanced PDF is not available.'
        )

        return redirect(
            'processing:processing_list'
        )

    try:

        file = job.enhanced_pdf.storage.open(
            job.enhanced_pdf.name,
            'rb'
        )

    except OSError:

        messages.error(
            request,
            'The generated PDF file could not be found.'
        )

        return redirect(
            'processing:processing_list'
        )

    response = FileResponse(
        file,
        as_attachment=True,
        filename=Path(job.enhanced_pdf.name).name,
        content_type='application/pdf'
    )

    response["X-Content-Type-Options"] = "nosniff"

    return response