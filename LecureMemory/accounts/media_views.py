from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404

from .models import Profile


@login_required
def serve_avatar(request, filename):

    profile = Profile.objects.filter(
        avatar=f"avatars/{filename}"
    ).first()

    if not profile:
        raise Http404("Avatar not found.")

    try:

        avatar = profile.avatar.open("rb")

    except OSError:

        raise Http404("Avatar not found.")

    response = FileResponse(
        avatar,
        filename=filename
    )

    response["X-Content-Type-Options"] = "nosniff"

    return response