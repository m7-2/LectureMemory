from pathlib import Path

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import FileResponse, Http404
from django.db import transaction
from django.db.models import Q
from django.views.decorators.cache import never_cache

from accounts.permissions import (
    is_admin,
    is_teacher,
    can_publish,
    can_review_publications,
)

from .models import Lecture
from .forms import LectureForm


# Lectures that the user can manage

def manageable_lectures(user):

    lectures = Lecture.objects.all()

    if is_admin(user):
        return lectures

    return lectures.filter(user=user)


# Lectures that the user can view

def visible_lectures(user):

    lectures = Lecture.objects.select_related(
        'user',
        'subject'
    )

    if is_admin(user):
        return lectures

    permissions = (
        Q(user=user) |
        Q(publication_status='published')
    )

    if is_teacher(user):

        permissions |= Q(
            publication_status='pending'
        )

    return lectures.filter(permissions)


# My lectures

@login_required
def lecture_list(request):

    lectures = Lecture.objects.filter(
        user=request.user
    ).select_related(
        'subject',
        'user'
    ).order_by('-created_at')

    return render(
        request,
        'lectures/lecture_list.html',
        {'lectures': lectures}
    )

# Create lecture

@login_required
def create_lecture(request):

    if request.method == 'POST':

        form = LectureForm(
            request.POST,
            request.FILES,
            user=request.user
        )

        if form.is_valid():

            lecture = form.save(commit=False)
            lecture.user = request.user
            lecture.save()

            messages.success(
                request,
                'Lecture uploaded successfully.'
            )

            return redirect(
                'lectures:lecture_detail',
                pk=lecture.pk
            )

    else:

        form = LectureForm(user=request.user)

    return render(
        request,
        'lectures/create_lecture.html',
        {'form': form}
    )


# Lecture details

@login_required
@never_cache
def lecture_detail(request, pk):

    lecture = get_object_or_404(
        visible_lectures(request.user),
        pk=pk
    )

    is_owner = lecture.user_id == request.user.pk

    can_manage = is_owner or is_admin(request.user)

    pdf_available = (
        bool(lecture.pdf_file) and
        lecture.pdf_file.storage.exists(
            lecture.pdf_file.name
        )
    )

    video_available = (
        bool(lecture.video_file) and
        lecture.video_file.storage.exists(
            lecture.video_file.name
        )
    )

    return render(
        request,
        'lectures/lecture_detail.html',
        {
            'lecture': lecture,
            'pdf_available': pdf_available,
            'video_available': video_available,
            'can_manage': can_manage,
            'is_owner': is_owner,
            'can_publish_directly': can_publish(
                request.user
            ),
            'can_review': (
                can_review_publications(request.user)
                and lecture.publication_status == 'pending'
            ),
        }
    )


# Protected lecture files

@login_required
@never_cache
def lecture_file(request, pk, file_type):

    lecture = get_object_or_404(
        visible_lectures(request.user),
        pk=pk
    )

    if file_type == 'pdf':

        file = lecture.pdf_file
        content_type = 'application/pdf'

    elif file_type == 'video':

        file = lecture.video_file

        extension = Path(file.name or '').suffix.lower()

        content_type = {
            '.mp4': 'video/mp4',
            '.mov': 'video/quicktime',
            '.mkv': 'video/x-matroska',
        }.get(
            extension,
            'application/octet-stream'
        )

    else:

        raise Http404('Invalid file type.')

    if not file:

        raise Http404('Lecture file is unavailable.')

    try:

        opened_file = file.storage.open(
            file.name,
            'rb'
        )

    except OSError:

        raise Http404('Lecture file was not found.')

    response = FileResponse(
        opened_file,
        content_type=content_type,
        filename=Path(file.name).name,
        as_attachment=False
    )

    response['X-Content-Type-Options'] = 'nosniff'

    return response


# Edit lecture

@login_required
@transaction.atomic
def edit_lecture(request, pk):

    lecture = get_object_or_404(
        manageable_lectures(
            request.user
        ).select_for_update(),
        pk=pk
    )

    if lecture.publication_status in [
        'pending',
        'published'
    ]:

        messages.warning(
            request,
            'Make the lecture private before editing.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    if lecture.status == 'processing':

        messages.warning(
            request,
            'You cannot edit while AI processing is running.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    if request.method == 'POST':

        form = LectureForm(
            request.POST,
            request.FILES,
            instance=lecture,
            user=lecture.user
        )

        if form.is_valid():

            form.save()

            messages.success(
                request,
                'Lecture updated successfully.'
            )

            return redirect(
                'lectures:lecture_detail',
                pk=lecture.pk
            )

    else:

        form = LectureForm(
            instance=lecture,
            user=lecture.user
        )

    return render(
        request,
        'lectures/edit_lecture.html',
        {
            'form': form,
            'lecture': lecture
        }
    )


# Delete lecture

@login_required
@transaction.atomic
def delete_lecture(request, pk):

    lecture = get_object_or_404(
        manageable_lectures(
            request.user
        ).select_for_update(),
        pk=pk
    )

    if lecture.status == 'processing':

        messages.warning(
            request,
            'You cannot delete while AI processing is running.'
        )

        return redirect(
            'lectures:lecture_detail',
            pk=lecture.pk
        )

    if request.method == 'POST':

        lecture.delete()

        messages.success(
            request,
            'Lecture deleted successfully.'
        )

        return redirect('lectures:lecture_list')

    return render(
        request,
        'lectures/delete_lecture.html',
        {'lecture': lecture}
    )
    