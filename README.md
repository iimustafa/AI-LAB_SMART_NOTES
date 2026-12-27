# Smart Notes

A note-taking web app that answers back. Write a note once, then search it, ask it questions,
and mix it with another note to get a new idea. Built with Django and the Gemini API.

![The Smart Notes home page: a blue banner with a search box, and note cards with pictures](docs/screenshots/home.png)

## Features

| Feature | What it does |
| --- | --- |
| **Search** | Finds notes by a word in the title or text, while you type |
| **Edit** | Changes a note, with a word count and a warning before unsaved work is lost |
| **Delete** | Asks for confirmation first |
| **Summarize** | Writes a short summary and saves it with the note |
| **Suggest tags** | Chooses up to five tags and saves them with the note |
| **Ask about a note** | Answers a question using only that note |
| **Ask my notes** | Answers a question from all notes and links to the ones it used |
| **Friendly AI errors** | Explains a missing key, no internet, a reached limit and other problems in plain words |
| **Idea mixer** | Finds a hidden connection between two notes and invents a project that needs both |
| **AI news** | Adds a note, with its source, when a new AI model is released |

The interface works on phones and computers, in light and dark mode, and shows Arabic notes from
right to left. Text written by the AI is highlighted in yellow, so it is easy to tell apart from
your own words.

## Screenshots

### Summary, tags and questions beside the note

![A note about Python lists with an AI summary, tags and an answered question next to it](docs/screenshots/note.png)

### Ask my notes

![A question about the school website, its answer, and a link to the note it came from](docs/screenshots/ask-my-notes.png)

### Idea mixer

![Two chosen notes and the new project idea made from them](docs/screenshots/idea-mixer.png)

### AI news

![A news note with its picture, publication date and a link to the original article](docs/screenshots/ai-news.png)

### Dark mode

![The home page in dark mode with topic drawings on the note cards](docs/screenshots/dark-mode.png)

### On a phone

<img src="docs/screenshots/mobile-home.png" alt="The home page on a phone" width="260"> <img src="docs/screenshots/mobile-arabic.png" alt="An Arabic note on a phone" width="260">

## Getting started

You need Python 3.12 or newer.

**1. Install the packages.** Open a terminal in this folder.

macOS or Linux:

    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt

Windows:

    python -m venv venv
    venv\Scripts\activate
    pip install -r requirements.txt

**2. Add your Gemini key.** Get a free key from https://aistudio.google.com/apikey. Then copy the
example file and paste your key into `NotesApp/.env`.

macOS or Linux:

    cd NotesApp
    cp .env.example .env

Windows:

    cd NotesApp
    copy .env.example .env

Git ignores `.env`. Never commit it or share your key. Without a key, everything except the AI
features still works.

**3. Start the app.**

    python manage.py migrate
    python manage.py loaddata sample_notes
    python manage.py runserver

Open http://127.0.0.1:8000. You should see three sample notes. The app also looks for AI news when
the home page opens, so more notes can appear after a few seconds.

## AI news

While the home page is open, the app checks the news feeds every three hours. It reads the feeds of
OpenAI, Google, DeepMind and Mistral, and two news sites that cover other companies. Gemini picks out
the new models and writes a short note about each one.

To check from the terminal, or on a schedule:

    python manage.py check_news

## Run the tests

    python manage.py test

The tests use pretend AI answers and pretend news, so they need no key and no internet.

## Where things are

| Path | Contents |
| --- | --- |
| `NotesApp/notes/views.py` | The pages |
| `NotesApp/notes/ai.py` | All requests to Gemini, and the error messages |
| `NotesApp/notes/news.py` | Reading the news feeds |
| `NotesApp/notes/topics.py` | Choosing a drawing from a note's words |
| `NotesApp/notes/static/notes/` | Styles, interactions, font and drawings |
| `NotesApp/notes/tests.py` | The tests |

## Good to know

- **Privacy:** the AI features send note text to Google. On the free plan, Google may use it to improve
  its products, so do not store private information in the notes.
- **Accuracy:** the AI can make mistakes. Check important facts in the note or the linked article.
- **Local use only:** the app has no login and runs with Django's development settings. It needs both
  changed before it goes online.
- **Credits:** pictures in news notes belong to the sites they link to. The Readex Pro font is used under the
  [SIL Open Font License](NotesApp/notes/static/notes/fonts/OFL.txt).

## Course material

Smart Notes was built as the project of the course "AI for Django beginners". The other folders belong to its lessons.

| Folder | Used in |
| --- | --- |
| `lesson_02/` | Lesson 2: the next-word program |
| `lesson_06/notes_bugs/` | Lesson 6: a notes app with three bugs |
| `lesson_07/unsafe_view.py` | Lesson 7: unsafe code to review |
| `NotesApp/` | Lessons 4, 5 and 7 to 19: the app in this README |
