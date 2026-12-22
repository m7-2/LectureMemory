from django.contrib import admin
from django.urls import path, include

from accounts.media_views import serve_avatar


urlpatterns = [

    path('', include('main.urls')),

    path('admin/', admin.site.urls),

    path('accounts/', include('accounts.urls')),

    path('lectures/', include('lectures.urls')),

    path('subjects/', include('subjects.urls')),

    path('processing/', include('processing.urls')),

    path('quizzes/', include('quizzes.urls')),

    path('term-match/', include('term_match.urls')),

    path(
        'media/avatars/<str:filename>/',
        serve_avatar,
        name='serve_avatar'
    ),

]