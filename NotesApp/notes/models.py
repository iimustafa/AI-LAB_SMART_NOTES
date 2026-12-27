from urllib.parse import urlsplit

from django.db import models

from .topics import pick_topic


class Note(models.Model):
    title = models.CharField(max_length=200)
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    # Written by the AI
    summary = models.TextField(blank=True)
    tags = models.JSONField(default=list, blank=True)

    # The article an automatic AI news note was written from
    source_url = models.URLField(max_length=500, blank=True)
    image_url = models.URLField(max_length=1000, blank=True)
    published_on = models.DateField(null=True, blank=True)

    @property
    def art(self):
        """The drawing for this note, such as notes/art/code.svg."""
        return f"notes/art/{pick_topic(self.title, self.body, self.tags)}.svg"

    @property
    def tone(self):
        """One of four background papers, so neighbours look different."""
        return (self.pk or 0) % 4

    @property
    def source_name(self):
        return urlsplit(self.source_url).hostname or ""

    def __str__(self):
        return self.title


class NewsItem(models.Model):
    """A headline we already looked at, so we never handle it twice."""

    link = models.URLField(max_length=500, unique=True)
    model_name = models.CharField(max_length=200, blank=True)  # empty: not a new model


class NewsCheck(models.Model):
    """One row that remembers when we last looked for news."""

    checked_at = models.DateTimeField()
