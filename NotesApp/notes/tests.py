from datetime import datetime, timedelta, timezone
from email.utils import format_datetime
from unittest.mock import patch

import httpx2
from django.contrib.staticfiles import finders
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from google import genai
from google.genai import types

from . import ai, news
from .topics import TOPICS, pick_topic
from .models import NewsCheck, NewsItem, Note


class NoteTests(TestCase):
    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="A list keeps items in order.")

    def test_list_page_shows_the_note(self):
        response = self.client.get(reverse("note_list"))
        self.assertContains(response, "Python lists")

    def test_detail_page_shows_the_body(self):
        response = self.client.get(reverse("note_detail", args=[self.note.pk]))
        self.assertContains(response, "A list keeps items in order.")

    def test_can_create_a_note(self):
        self.client.post(reverse("note_create"), {"title": "Django", "body": "A web framework."})
        self.assertTrue(Note.objects.filter(title="Django").exists())

    def test_search_looks_in_title_and_body(self):
        Note.objects.create(title="Django", body="A web framework.")
        for word in ["django", "FRAMEWORK"]:
            response = self.client.get(reverse("note_list"), {"q": word})
            self.assertContains(response, "Django")
            self.assertNotContains(response, "Python lists")

    def test_edit_changes_the_note_and_removes_the_old_summary(self):
        self.note.summary = "Old summary"
        self.note.save()
        self.client.post(reverse("note_edit", args=[self.note.pk]), {"title": "Tuples", "body": "New"})
        self.note.refresh_from_db()
        self.assertEqual((self.note.title, self.note.body, self.note.summary), ("Tuples", "New", ""))

    def test_delete_asks_first(self):
        url = reverse("note_delete", args=[self.note.pk])
        self.assertContains(self.client.get(url), "Delete this note?")
        self.assertTrue(Note.objects.filter(pk=self.note.pk).exists())
        self.client.post(url)
        self.assertFalse(Note.objects.filter(pk=self.note.pk).exists())


class PictureTests(TestCase):
    def test_topic_comes_from_the_words(self):
        self.assertEqual(pick_topic("Python lists and dictionaries", ""), "data")
        self.assertEqual(pick_topic("Team meeting", ""), "team")
        self.assertEqual(pick_topic("النماذج والأمان في Django", "csrf_token يحمي النماذج"), "security")
        self.assertEqual(pick_topic("Saturday", "I met a friend."), "idea")
        self.assertEqual(pick_topic("Saturday", "", ["music"]), "music")

    def test_every_topic_has_a_picture(self):
        for topic in [*TOPICS, "idea"]:
            self.assertIsNotNone(finders.find(f"notes/art/{topic}.svg"), topic)

    def test_notes_can_be_filtered(self):
        Note.objects.create(title="Mine", body="x")
        Note.objects.create(title="GPT-9", body="x", source_url="https://openai.com/a")
        self.assertNotContains(self.client.get(reverse("note_list"), {"show": "mine"}), "GPT-9")
        self.assertNotContains(self.client.get(reverse("note_list"), {"show": "news"}), "Mine")


class AIPageTests(TestCase):
    """The pages, with a pretend answer in place of the real AI."""

    def setUp(self):
        self.note = Note.objects.create(title="Python lists", body="Lists keep order.")
        self.other = Note.objects.create(title="School website", body="Sara designs it.")

    def test_summary_is_saved(self):
        with patch("notes.ai._call_gemini", return_value="Short version"):
            response = self.client.post(reverse("note_summarize", args=[self.note.pk]), follow=True)
        self.assertContains(response, "Short version")
        self.note.refresh_from_db()
        self.assertEqual(self.note.summary, "Short version")

    def test_tags_are_cleaned_and_saved(self):
        reply = ai.TagsReply(tags=["#Python", "python", " ", "lists"])
        with patch("notes.ai._call_gemini", return_value=reply):
            self.client.post(reverse("note_tags", args=[self.note.pk]))
        self.note.refresh_from_db()
        self.assertEqual(self.note.tags, ["python", "lists"])

    def test_ask_one_note(self):
        with patch("notes.ai._call_gemini", return_value="Yes, they do."):
            response = self.client.post(reverse("note_ask", args=[self.note.pk]), {"question": "Order?"})
        self.assertContains(response, "Yes, they do.")

    def test_ask_all_notes_links_only_real_sources(self):
        reply = ai.NotesReply(answer="Sara", source_note_ids=[self.other.pk, 9999])
        with patch("notes.ai._call_gemini", return_value=reply) as call:
            response = self.client.post(reverse("ask_notes"), {"question": "Who designs it?"})
        self.assertIn("Lists keep order.", call.call_args.args[0])
        self.assertIn("Sara designs it.", call.call_args.args[0])
        self.assertEqual(response.context["sources"], [self.other])

    def test_idea_can_be_mixed_and_saved(self):
        reply = ai.IdeaReply(title="List the team", connection="C", idea="I", first_step="F")
        with patch("notes.ai._call_gemini", return_value=reply):
            response = self.client.post(
                reverse("idea_mixer"), {"first": self.note.pk, "second": self.other.pk}
            )
        self.assertContains(response, "List the team")
        saved = {"title": response.context["save_title"], "body": response.context["save_body"]}
        self.client.post(reverse("note_create"), saved)
        self.assertTrue(Note.objects.filter(title="List the team").exists())

    def test_idea_mixer_needs_two_different_notes(self):
        with patch("notes.ai._call_gemini") as call:
            response = self.client.post(
                reverse("idea_mixer"), {"first": self.note.pk, "second": self.note.pk}
            )
        self.assertContains(response, "Choose two different notes.")
        call.assert_not_called()

    def test_every_ai_page_shows_a_friendly_error(self):
        pages = [
            (reverse("note_summarize", args=[self.note.pk]), {}),
            (reverse("note_tags", args=[self.note.pk]), {}),
            (reverse("note_ask", args=[self.note.pk]), {"question": "Why?"}),
            (reverse("ask_notes"), {"question": "Why?"}),
            (reverse("idea_mixer"), {"first": self.note.pk, "second": self.other.pk}),
        ]
        for url, data in pages:
            with self.subTest(url=url), patch("notes.ai._call_gemini", side_effect=ai.AIError("AI is resting")):
                self.assertContains(self.client.post(url, data, follow=True), "AI is resting")


@override_settings(GEMINI_API_KEY="test")
class GeminiCallTests(SimpleTestCase):
    """The real SDK, talking to a pretend server."""

    def call(self, status=200, text="Hello", finish="STOP", reply_type=None, network_error=None,
             error_text="secret details", blocked=False):
        def server(request):
            if network_error:
                raise network_error("failed", request=request)
            if status != 200:
                return httpx2.Response(status, json={"error": {"code": status, "message": error_text}})
            if blocked:
                return httpx2.Response(200, json={"promptFeedback": {"blockReason": "SAFETY"}})
            return httpx2.Response(200, json={"candidates": [
                {"content": {"role": "model", "parts": [{"text": text}]}, "finishReason": finish}
            ]})

        client = genai.Client(api_key="test", http_options=types.HttpOptions(
            httpx_client=httpx2.Client(transport=httpx2.MockTransport(server)),
        ))
        with patch("notes.ai.genai.Client", return_value=client):
            return ai._call_gemini("Hi", reply_type)

    def test_good_replies(self):
        self.assertEqual(self.call(), "Hello")
        self.assertEqual(self.call(text='{"tags": ["a"]}', reply_type=ai.TagsReply).tags, ["a"])

    @override_settings(GEMINI_API_KEY="")
    def test_missing_key(self):
        with self.assertRaisesMessage(ai.AIError, "GEMINI_API_KEY"):
            ai._call_gemini("Hi")

    def test_problems_become_friendly_errors(self):
        problems = [
            ({"status": 403}, "key"),
            ({"status": 400, "error_text": "API key not valid."}, "key"),
            ({"status": 400}, "could not process"),
            ({"status": 429}, "free AI limit"),
            ({"status": 503}, "busy"),
            ({"network_error": httpx2.ConnectError}, "internet"),
            ({"network_error": httpx2.ReadTimeout}, "too long"),
            ({"blocked": True}, "declined"),
            ({"finish": "SAFETY"}, "declined"),
            ({"finish": "MAX_TOKENS"}, "did not finish"),
            ({"text": ""}, "empty"),
            ({"text": '{"tags": [', "reply_type": ai.TagsReply}, "could not read"),
        ]
        for problem, expected in problems:
            with self.subTest(problem=problem):
                with self.assertRaises(ai.AIError) as caught:
                    self.call(**problem)
                self.assertIn(expected, str(caught.exception))
                self.assertNotIn("secret details", str(caught.exception))


class NewsTests(TestCase):
    """Pretend feeds and a pretend AI."""

    def setUp(self):
        self.pages = {"https://openai.com/a": "<meta property='og:image' content='/pic.png'><nav>Menu</nav><p>GPT-9 is <b>out</b>.</p>"}
        self.items = [("GPT-9 is here", "https://openai.com/a", 1), ("New office", "https://openai.com/b", 1)]
        self.offline = False
        self.asked = []
        self.announces = True

    def download(self, url):
        request = httpx2.Request("GET", url)
        if self.offline:
            raise httpx2.ConnectError("offline", request=request)
        if url == news.FEEDS[0]:
            now = datetime.now(timezone.utc)
            text = "<rss><channel>" + "".join(
                f"<item><title>{title}</title><link>{link}</link>"
                f"<pubDate>{format_datetime(now - timedelta(days=days))}</pubDate></item>"
                for title, link, days in self.items
            ) + "</channel></rss>"
        elif url in self.pages:
            text = self.pages[url]
        else:
            raise httpx2.ConnectError("no such page", request=request)
        return httpx2.Response(200, text=text, request=request)

    def gemini(self, prompt, reply_type=None):
        self.asked.append(prompt)
        if reply_type is ai.ReleasesReply:
            lines = [line for line in prompt.splitlines() if "GPT-9 is here" in line]
            return reply_type(releases=[
                {"headline_number": int(line.split(".")[0]), "company": "OpenAI", "model_name": "GPT-9"}
                for line in lines
            ] + [{"headline_number": 99, "company": "X", "model_name": "Made up"}])
        return reply_type(
            announces_this_model=self.announces, model_name="GPT-9", company="OpenAI", body="A new model."
        )

    def check(self, **data):
        with patch("notes.news._download", self.download), patch("notes.ai._call_gemini", self.gemini):
            return self.client.post(reverse("check_news"), data, follow=True)

    def allow_next_check(self):
        NewsCheck.objects.update(checked_at=datetime.now(timezone.utc) - timedelta(days=1))

    def test_a_release_becomes_a_note_with_its_source(self):
        self.assertContains(self.check(auto="yes"), "New AI news added: GPT-9 (OpenAI)")
        note = Note.objects.get()
        self.assertEqual((note.source_url, note.tags), ("https://openai.com/a", ["ai news", "openai"]))
        self.assertEqual(note.image_url, "https://openai.com/pic.png")
        self.assertEqual(note.published_on, (datetime.now(timezone.utc) - timedelta(days=1)).date())
        self.assertContains(self.client.get(reverse("note_list")), "https://openai.com/pic.png")
        self.assertIn("GPT-9 is out", self.asked[1])
        self.assertNotIn("Menu", self.asked[1])
        self.assertContains(self.client.get(reverse("note_detail", args=[note.pk])), "https://openai.com/a")

    def test_a_deleted_note_does_not_come_back(self):
        self.check()
        Note.objects.all().delete()
        self.allow_next_check()
        self.assertContains(self.check(), "No new AI models")
        self.assertEqual(Note.objects.count(), 0)
        self.assertEqual(len(self.asked), 2)  # nothing new, so the AI was not asked again

    def test_known_models_are_sent_to_the_ai(self):
        self.check()
        self.allow_next_check()
        self.items.append(("More about GPT-9", "https://openai.com/c", 0))
        self.check()
        self.assertIn("we already have them: GPT-9.", self.asked[-1])

    def test_automatic_checks_wait(self):
        self.check(auto="yes")
        self.items.append(("GPT-9 is here again", "https://openai.com/c", 0))
        self.check(auto="yes")
        self.assertEqual(Note.objects.count(), 1)

    def test_old_news_and_unknown_sites_are_ignored(self):
        self.items = [("GPT-9 is here", "https://openai.com/a", 60),
                      ("GPT-9 is here", "https://evil.example/a", 1),
                      ("GPT-9 is here", "http://openai.com/a", 1)]
        self.check()
        self.assertEqual(self.asked, [])

    def test_errors_are_shown_only_when_the_user_asked(self):
        self.offline = True
        self.assertContains(self.check(), "Could not reach the news sites")
        self.allow_next_check()
        self.assertNotContains(self.check(auto="yes"), "Could not reach the news sites")

    def test_an_article_about_something_else_is_skipped(self):
        self.announces = False
        self.assertContains(self.check(), "No new AI models")
        self.assertEqual(Note.objects.count(), 0)
        self.assertEqual(NewsItem.objects.get(link="https://openai.com/a").model_name, "")

    def test_a_release_without_a_picture_still_becomes_a_note(self):
        for page in ["<p>GPT-9 is out.</p>", "<meta property='og:image' content='http://x.com/a.png'>", None]:
            with self.subTest(page=page):
                Note.objects.all().delete()
                NewsItem.objects.all().delete()
                NewsCheck.objects.all().delete()
                self.pages = {"https://openai.com/a": page} if page else {}
                self.check()
                self.assertEqual(Note.objects.get().image_url, "")

    def test_companies_take_turns(self):
        releases = [{"company": c} for c in ["OpenAI", "openai", "Google", "OpenAI", "Mistral"]]
        order = [r["company"] for r in news._mix_companies(releases)]
        self.assertEqual(order, ["OpenAI", "Google", "Mistral", "openai", "OpenAI"])

    def test_a_failed_ai_call_is_tried_again_next_time(self):
        with patch("notes.news._download", self.download), \
                patch("notes.ai._call_gemini", side_effect=ai.AIError("AI is resting")):
            self.assertContains(self.client.post(reverse("check_news"), follow=True), "AI is resting")
        self.assertEqual(NewsItem.objects.count(), 0)
        self.allow_next_check()
        self.check()
        self.assertEqual(Note.objects.count(), 1)
