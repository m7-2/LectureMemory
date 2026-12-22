from django.db import models
from django.conf import settings
from django.core.validators import FileExtensionValidator


class Lecture(models.Model):

    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('processing', 'Processing'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
    ]

    PUBLICATION_CHOICES = [
        ('private', 'Private'),
        ('pending', 'Pending Approval'),
        ('published', 'Published'),
        ('rejected', 'Rejected'),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='lectures'
    )

    subject = models.ForeignKey(
        'subjects.Subject',
        on_delete=models.CASCADE,
        related_name='lectures'
    )

    source_lecture = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='saved_copies'
    )

    title = models.CharField(max_length=200)

    description = models.TextField(blank=True)

    pdf_file = models.FileField(
        upload_to='lectures/pdfs/',
        blank=True,
        validators=[
            FileExtensionValidator(['pdf'])
        ]
    )

    video_file = models.FileField(
        upload_to='lectures/videos/',
        blank=True,
        validators=[
            FileExtensionValidator(['mp4', 'mov', 'mkv'])
        ]
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='pending'
    )

    publication_status = models.CharField(
        max_length=20,
        choices=PUBLICATION_CHOICES,
        default='private',
        db_index=True
    )

    publication_requested_at = models.DateTimeField(
        null=True,
        blank=True
    )

    publication_reviewed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    publication_reviewed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviewed_lectures'
    )

    publication_rejection_reason = models.TextField(
        blank=True
    )

    published_at = models.DateTimeField(
        null=True,
        blank=True
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'source_lecture'],
                name='unique_user_saved_lecture'
            )
        ]

    def __str__(self):
        return self.title

    @property
    def is_published(self):
        return self.publication_status == 'published'