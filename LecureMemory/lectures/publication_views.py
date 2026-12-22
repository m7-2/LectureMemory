import logging

from pathlib import Path
from uuid import uuid4

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.views.decorators.http import require_POST
from django.core.exceptions import PermissionDenied, ValidationError
from django.forms import ModelChoiceField
from django.http import Http404
from django.db import transaction
from django.utils import timezone

from accounts.permissions import (
    is_admin,
    can_publish,
    can_review_publications,
)

from subjects.models import Subject
from .models import Lecture


logger = logging.getLogger(__name__)


# Check available lecture files

def has_available_file(lecture):

    for file in (lecture.pdf_file, lecture.video_file):

        if file and file.storage.exists(file.name):
            return True

    return False


# Get manageable lecture

def get_manageable_lecture(user, pk):

    lectures = Lecture.objects.select_for_update()

    if not is_admin(user):

        lectures = lectures.filter(user=user)

    return get_object_or_404(lectures, pk=pk)


# Request publication or publish directly

@login_required
@require_POST
@transaction.atomic
def request_publication(request, pk):

    lecture = get_manageable_lecture(request.user, pk)

    if lecture.publication_status not in [
        'private',
        'rejected',
    ]:

        messages.warning(
            request,
            'This lecture already has a publication request.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    if not has_available_file(lecture):

        messages.error(
            request,
            'No lecture files are available for publication.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    lecture.publication_requested_at = timezone.now()

    lecture.publication_rejection_reason = ''

    if can_publish(request.user):

        lecture.publication_status = 'published'

        lecture.publication_reviewed_by = request.user

        lecture.publication_reviewed_at = timezone.now()

        lecture.published_at = timezone.now()

        messages.success(
            request,
            'Lecture published successfully.'
        )

    else:

        lecture.publication_status = 'pending'

        lecture.publication_reviewed_by = None

        lecture.publication_reviewed_at = None

        lecture.published_at = None

        messages.success(
            request,
            'Publication request sent for teacher approval.'
        )

    lecture.save(update_fields=[
        'publication_status',
        'publication_requested_at',
        'publication_reviewed_by',
        'publication_reviewed_at',
        'publication_rejection_reason',
        'published_at',
        'updated_at',
    ])

    return redirect(
        'lectures:lecture_detail',
        pk=lecture.pk
    )


# Teacher publication requests

@login_required
def publication_requests(request):

    if not can_review_publications(request.user):

        raise PermissionDenied

    lectures = Lecture.objects.filter(
        publication_status='pending'
    ).select_related(
        'user',
        'subject'
    ).order_by('-publication_requested_at')

    return render(
        request,
        'lectures/publication_requests.html',
        {'lectures': lectures}
    )


# Approve or reject publication

@login_required
@require_POST
@transaction.atomic
def review_publication(request, pk):

    if not can_review_publications(request.user):

        raise PermissionDenied

    lecture = get_object_or_404(
        Lecture.objects.select_for_update(),
        pk=pk,
        publication_status='pending'
    )

    action = request.POST.get('action')

    reason = request.POST.get('reason', '').strip()

    if action == 'approve':

        if not has_available_file(lecture):

            messages.error(
                request,
                'Cannot publish unavailable files.'
            )

            return redirect(
                'lectures:publication_requests'
            )

        lecture.publication_status = 'published'

        lecture.published_at = timezone.now()

        lecture.publication_rejection_reason = ''

        messages.success(
            request,
            'Lecture approved and published.'
        )

    elif action == 'reject':

        if not reason or len(reason) > 1000:

            messages.error(
                request,
                'Enter a rejection reason of up to 1000 characters.'
            )

            return redirect(
                'lectures:publication_requests'
            )

        lecture.publication_status = 'rejected'

        lecture.publication_rejection_reason = reason

        lecture.published_at = None

        messages.success(
            request,
            'Publication request rejected.'
        )

    else:

        messages.error(
            request,
            'Invalid action.'
        )

        return redirect(
            'lectures:publication_requests'
        )

    lecture.publication_reviewed_by = request.user

    lecture.publication_reviewed_at = timezone.now()

    lecture.save(update_fields=[
        'publication_status',
        'publication_rejection_reason',
        'published_at',
        'publication_reviewed_by',
        'publication_reviewed_at',
        'updated_at',
    ])

    return redirect(
        'lectures:publication_requests'
    )


# Cancel request or unpublish lecture

@login_required
@require_POST
@transaction.atomic
def withdraw_publication(request, pk):

    lecture = get_manageable_lecture(request.user, pk)

    lecture.publication_status = 'private'

    lecture.publication_requested_at = None

    lecture.publication_reviewed_at = None

    lecture.publication_reviewed_by = None

    lecture.publication_rejection_reason = ''

    lecture.published_at = None

    lecture.save(update_fields=[
        'publication_status',
        'publication_requested_at',
        'publication_reviewed_at',
        'publication_reviewed_by',
        'publication_rejection_reason',
        'published_at',
        'updated_at',
    ])

    messages.success(
        request,
        'Lecture is now private.'
    )

    return redirect(
        'lectures:lecture_detail',
        pk=lecture.pk
    )


# Public Lectures

@login_required
def public_lectures(request):

    lectures = Lecture.objects.filter(
        publication_status='published'
    ).select_related(
        'user',
        'subject'
    ).order_by('-published_at', '-pk')

    subjects = Subject.objects.filter(
        user=request.user
    ).order_by('name')

    saved_source_ids = set(
        Lecture.objects.filter(
            user=request.user,
            source_lecture__isnull=False
        ).values_list(
            'source_lecture_id',
            flat=True
        )
    )

    return render(
        request,
        'lectures/public_lectures.html',
        {
            'lectures': lectures,
            'subjects': subjects,
            'saved_source_ids': saved_source_ids,
        }
    )


# Save Public Lecture

@login_required
@require_POST
def save_public_lecture(request, pk):

    field = ModelChoiceField(
        queryset=Subject.objects.filter(
            user=request.user
        )
    )

    try:

        subject = field.clean(
            request.POST.get('subject')
        )

    except ValidationError:

        messages.error(
            request,
            'Please select one of your subjects.'
        )

        return redirect(
            'lectures:public_lectures'
        )

    written_files = []

    try:

        with transaction.atomic():

            source = get_object_or_404(
                Lecture.objects.select_for_update(),
                pk=pk,
                publication_status='published'
            )

            if source.user_id == request.user.id:

                return redirect(
                    'lectures:lecture_detail',
                    pk=source.pk
                )

            existing = Lecture.objects.filter(
                user=request.user,
                source_lecture=source
            ).first()

            if existing:

                messages.info(
                    request,
                    'You already saved this lecture.'
                )

                return redirect(
                    'lectures:lecture_detail',
                    pk=existing.pk
                )

            saved = Lecture(
                user=request.user,
                subject=subject,
                source_lecture=source,
                title=source.title,
                description=source.description,
                status='pending',
                publication_status='private',
            )

            for name in ('pdf_file', 'video_file'):

                original = getattr(source, name)

                if not original:
                    continue

                destination = getattr(saved, name)

                filename = uuid4().hex + Path(
                    original.name
                ).suffix

                with original.storage.open(
                    original.name, 'rb'
                ) as opened:

                    destination.save(
                        filename,
                        opened,
                        save=False
                    )

                written_files.append(
                    (
                        destination.storage,
                        destination.name
                    )
                )

            if not written_files:

                messages.error(
                    request,
                    'No lecture files are available.'
                )

                return redirect(
                    'lectures:public_lectures'
                )

            saved.save()

    except Http404:

        raise

    except Exception:

        for storage, name in written_files:

            try:
                storage.delete(name)

            except Exception:

                logger.exception(
                    'Could not clean up a copied lecture file.'
                )

        logger.exception(
            'Could not save public lecture.'
        )

        messages.error(
            request,
            'Could not save this lecture. Please try again.'
        )

        return redirect(
            'lectures:public_lectures'
        )

    messages.success(
        request,
        'Lecture saved to My Lectures.'
    )

    return redirect(
        'lectures:lecture_detail',
        pk=saved.pk
    )


# My Publication Requests

@login_required
def my_requests(request):

    lectures = Lecture.objects.filter(
        user=request.user,
        publication_status__in=[
            'pending',
            'published',
            'rejected',
        ]
    ).select_related(
        'subject'
    ).order_by('-publication_requested_at')

    return render(
        request,
        'lectures/my_requests.html',
        {'lectures': lectures}
    )