from django.core.management.base import BaseCommand, CommandError

from notes import ai, news


class Command(BaseCommand):
    help = "Add a note for each new AI model release."

    def handle(self, *args, **options):
        news.start_check()
        try:
            notes = news.add_new_releases()
        except (ai.AIError, news.NewsError) as error:
            raise CommandError(str(error)) from error
        for note in notes:
            self.stdout.write(f"Added: {note.title}")
        if not notes:
            self.stdout.write("No new AI models.")
