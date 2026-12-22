from django.urls import path

from . import views
from . import publication_views


app_name = 'lectures'


urlpatterns = [

    path(
        '',
        views.lecture_list,
        name='lecture_list'
    ),

    path(
        'create/',
        views.create_lecture,
        name='create_lecture'
    ),

    path(
        'publication-requests/',
        publication_views.publication_requests,
        name='publication_requests'
    ),

    path(
        '<int:pk>/publish/',
        publication_views.request_publication,
        name='request_publication'
    ),

    path(
        '<int:pk>/review/',
        publication_views.review_publication,
        name='review_publication'
    ),

    path(
        '<int:pk>/withdraw/',
        publication_views.withdraw_publication,
        name='withdraw_publication'
    ),

    path(
        '<int:pk>/',
        views.lecture_detail,
        name='lecture_detail'
    ),

    path(
        '<int:pk>/edit/',
        views.edit_lecture,
        name='edit_lecture'
    ),

    path(
        '<int:pk>/delete/',
        views.delete_lecture,
        name='delete_lecture'
    ),

    path(
        '<int:pk>/file/<str:file_type>/',
        views.lecture_file,
        name='lecture_file'
    ),

    path(
        'public/',
        publication_views.public_lectures,
        name='public_lectures'
    ),

    path(
        'my-requests/',
        publication_views.my_requests,
        name='my_requests'
    ),

    path(
        '<int:pk>/save/',
        publication_views.save_public_lecture,
        name='save_public_lecture'
    ),

]