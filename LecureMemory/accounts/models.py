from django.db import models
from django.conf import settings
from django.core.files.storage import storages


def get_avatar_storage():

    return storages["default"]


class Profile(models.Model):

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='profile'
    )

    avatar = models.ImageField(
        storage=get_avatar_storage,
        upload_to='avatars/',
        blank=True
    )

    def __str__(self):

        return self.user.username