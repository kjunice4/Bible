from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import urlopen

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, RoundedRectangle
from kivy.properties import NumericProperty, StringProperty
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.button import Button
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.label import Label
from kivy.uix.scrollview import ScrollView


Window.size = (1100, 650)

SIDEBAR_WIDTH = 0.25
SWIPE_THRESHOLD = 100
PAGE_FLIP_DURATION = 0.35

KJV_DATA_URL = (
    "https://raw.githubusercontent.com/aruljohn/"
    "Bible-kjv/master/{filename}"
)

BIBLE_BOOKS = [
    ("Genesis", "Genesis.json"),
    ("Exodus", "Exodus.json"),
    ("Leviticus", "Leviticus.json"),
    ("Numbers", "Numbers.json"),
    ("Deuteronomy", "Deuteronomy.json"),
    ("Joshua", "Joshua.json"),
    ("Judges", "Judges.json"),
    ("Ruth", "Ruth.json"),
    ("1 Samuel", "1Samuel.json"),
    ("2 Samuel", "2Samuel.json"),
    ("1 Kings", "1Kings.json"),
    ("2 Kings", "2Kings.json"),
    ("1 Chronicles", "1Chronicles.json"),
    ("2 Chronicles", "2Chronicles.json"),
    ("Ezra", "Ezra.json"),
    ("Nehemiah", "Nehemiah.json"),
    ("Esther", "Esther.json"),
    ("Job", "Job.json"),
    ("Psalms", "Psalms.json"),
    ("Proverbs", "Proverbs.json"),
    ("Ecclesiastes", "Ecclesiastes.json"),
    ("Song of Solomon", "SongofSolomon.json"),
    ("Isaiah", "Isaiah.json"),
    ("Jeremiah", "Jeremiah.json"),
    ("Lamentations", "Lamentations.json"),
    ("Ezekiel", "Ezekiel.json"),
    ("Daniel", "Daniel.json"),
    ("Hosea", "Hosea.json"),
    ("Joel", "Joel.json"),
    ("Amos", "Amos.json"),
    ("Obadiah", "Obadiah.json"),
    ("Jonah", "Jonah.json"),
    ("Micah", "Micah.json"),
    ("Nahum", "Nahum.json"),
    ("Habakkuk", "Habakkuk.json"),
    ("Zephaniah", "Zephaniah.json"),
    ("Haggai", "Haggai.json"),
    ("Zechariah", "Zechariah.json"),
    ("Malachi", "Malachi.json"),
    ("Matthew", "Matthew.json"),
    ("Mark", "Mark.json"),
    ("Luke", "Luke.json"),
    ("John", "John.json"),
    ("Acts", "Acts.json"),
    ("Romans", "Romans.json"),
    ("1 Corinthians", "1Corinthians.json"),
    ("2 Corinthians", "2Corinthians.json"),
    ("Galatians", "Galatians.json"),
    ("Ephesians", "Ephesians.json"),
    ("Philippians", "Philippians.json"),
    ("Colossians", "Colossians.json"),
    ("1 Thessalonians", "1Thessalonians.json"),
    ("2 Thessalonians", "2Thessalonians.json"),
    ("1 Timothy", "1Timothy.json"),
    ("2 Timothy", "2Timothy.json"),
    ("Titus", "Titus.json"),
    ("Philemon", "Philemon.json"),
    ("Hebrews", "Hebrews.json"),
    ("James", "James.json"),
    ("1 Peter", "1Peter.json"),
    ("2 Peter", "2Peter.json"),
    ("1 John", "1John.json"),
    ("2 John", "2John.json"),
    ("3 John", "3John.json"),
    ("Jude", "Jude.json"),
    ("Revelation", "Revelation.json"),
]


class BookPage(FloatLayout):
    """A single Bible chapter page."""

    page_text = StringProperty("")
    page_number = NumericProperty(0)

    def __init__(
        self,
        page_text: str = "",
        page_number: int = 0,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)

        self.page_text = page_text
        self.page_number = page_number
        self.size_hint = (0.82, 0.82)
        self.pos_hint = {"center_x": 0.5, "center_y": 0.56}

        with self.canvas.before:
            Color(0.96, 0.91, 0.78, 1)
            self.page_background = RoundedRectangle(
                pos=self.pos,
                size=self.size,
                radius=[18],
            )

        self.bind(
            pos=self._update_background,
            size=self._update_background,
        )

        chapter_scroll = ScrollView(
            size_hint=(0.90, 0.78),
            pos_hint={"center_x": 0.5, "center_y": 0.57},
            do_scroll_x=False,
            bar_width=8,
        )

        self.content = Label(
            text=self.page_text,
            font_size=21,
            color=(0.15, 0.10, 0.05, 1),
            halign="left",
            valign="top",
            size_hint_y=None,
            markup=False,
            padding=(10, 10),
        )
        self.content.bind(
            width=self._update_content_text_size,
            texture_size=self._update_content_height,
        )

        chapter_scroll.add_widget(self.content)

        self.page_label = Label(
            text=f"Chapter {self.page_number}",
            font_size=16,
            color=(0.35, 0.25, 0.15, 1),
            size_hint=(1, 0.08),
            pos_hint={"center_x": 0.5, "y": 0.02},
        )

        self.add_widget(chapter_scroll)
        self.add_widget(self.page_label)

    def _update_content_text_size(
        self,
        instance: Label,
        width: float,
    ) -> None:
        instance.text_size = (width - 20, None)

    def _update_content_height(
        self,
        instance: Label,
        texture_size: tuple[float, float],
    ) -> None:
        instance.height = texture_size[1] + 20

    def _update_background(self, *_: Any) -> None:
        self.page_background.pos = self.pos
        self.page_background.size = self.size


class BibleReader(FloatLayout):
    """King James Bible reader using the original sidebar framework."""

    def __init__(
        self,
        cache_dir: Path,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)

        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)

        self.books = {
            self._book_key(title): {
                "title": title,
                "filename": filename,
                "current_page_index": 0,
                "pages": None,
            }
            for title, filename in BIBLE_BOOKS
        }

        self.selected_book_key = self._book_key("Genesis")
        self.is_animating = False
        self.is_loading = False
        self.touch_start_x = 0.0
        self.current_page: BookPage | None = None

        self._create_sidebar()
        self._create_book_area()
        self._create_navigation_buttons()
        self.load_book(self.selected_book_key)

    @staticmethod
    def _book_key(title: str) -> str:
        return title.lower().replace(" ", "_")

    def _create_sidebar(self) -> None:
        self.sidebar = BoxLayout(
            orientation="vertical",
            spacing=10,
            padding=12,
            size_hint=(SIDEBAR_WIDTH, 1),
            pos_hint={"x": 0, "y": 0},
        )

        with self.sidebar.canvas.before:
            Color(0.12, 0.08, 0.05, 1)
            self.sidebar_background = RoundedRectangle(
                pos=self.sidebar.pos,
                size=self.sidebar.size,
                radius=[0],
            )

        self.sidebar.bind(
            pos=self._update_sidebar_background,
            size=self._update_sidebar_background,
        )

        sidebar_title = Label(
            text="King James Bible",
            font_size=23,
            bold=True,
            color=(1, 0.92, 0.75, 1),
            size_hint=(1, 0.10),
        )

        testament_label = Label(
            text="66 Books",
            font_size=15,
            color=(0.85, 0.78, 0.65, 1),
            size_hint=(1, 0.06),
        )

        book_scroll = ScrollView(
            size_hint=(1, 0.69),
            do_scroll_x=False,
            bar_width=8,
        )

        book_list = BoxLayout(
            orientation="vertical",
            spacing=7,
            size_hint_y=None,
        )
        book_list.bind(minimum_height=book_list.setter("height"))

        self.book_buttons: dict[str, Button] = {}

        for title, _filename in BIBLE_BOOKS:
            book_key = self._book_key(title)
            button = Button(
                text=title,
                font_size=15,
                background_color=(0.35, 0.25, 0.18, 1),
                color=(1, 1, 1, 1),
                size_hint_y=None,
                height=44,
            )
            button.bind(
                on_release=lambda _, key=book_key: self.switch_book(key)
            )
            self.book_buttons[book_key] = button
            book_list.add_widget(button)

        book_scroll.add_widget(book_list)

        self.current_book_label = Label(
            text="Current Book:\nGenesis",
            font_size=16,
            color=(1, 0.92, 0.75, 1),
            halign="center",
            valign="middle",
            size_hint=(1, 0.15),
        )
        self.current_book_label.bind(
            size=lambda instance, size: setattr(
                instance,
                "text_size",
                size,
            )
        )

        self.sidebar.add_widget(sidebar_title)
        self.sidebar.add_widget(testament_label)
        self.sidebar.add_widget(book_scroll)
        self.sidebar.add_widget(self.current_book_label)
        self.add_widget(self.sidebar)

    def _update_sidebar_background(self, *_: Any) -> None:
        self.sidebar_background.pos = self.sidebar.pos
        self.sidebar_background.size = self.sidebar.size

    def _create_book_area(self) -> None:
        self.book_area = FloatLayout(
            size_hint=(1 - SIDEBAR_WIDTH, 1),
            pos_hint={"x": SIDEBAR_WIDTH, "y": 0},
        )
        self.add_widget(self.book_area)

    def _create_navigation_buttons(self) -> None:
        self.nav_bar = BoxLayout(
            orientation="horizontal",
            spacing=20,
            size_hint=(0.48, 0.10),
            pos_hint={"center_x": 0.625, "y": 0.02},
        )

        self.previous_button = Button(
            text="Previous Chapter",
            font_size=17,
            background_color=(0.35, 0.22, 0.12, 1),
            color=(1, 1, 1, 1),
        )
        self.next_button = Button(
            text="Next Chapter",
            font_size=17,
            background_color=(0.35, 0.22, 0.12, 1),
            color=(1, 1, 1, 1),
        )

        self.previous_button.bind(
            on_release=lambda _: self.previous_page()
        )
        self.next_button.bind(
            on_release=lambda _: self.next_page()
        )

        self.nav_bar.add_widget(self.previous_button)
        self.nav_bar.add_widget(self.next_button)
        self.add_widget(self.nav_bar)

    def switch_book(self, book_key: str) -> None:
        if self.is_animating or self.is_loading:
            return

        if book_key not in self.books:
            raise KeyError(f"Unknown Bible book key: {book_key}")

        if book_key == self.selected_book_key:
            return

        self.selected_book_key = book_key
        self.load_book(book_key)

    def load_book(self, book_key: str) -> None:
        if book_key not in self.books:
            raise KeyError(f"Unknown Bible book key: {book_key}")

        selected_book = self.books[book_key]
        self.current_book_label.text = (
            f"Current Book:\n{selected_book['title']}"
        )
        self._update_book_button_styles()

        if selected_book["pages"] is not None:
            self._display_current_chapter()
            return

        self.is_loading = True
        self._show_status_page(
            f"{selected_book['title']}\n\n"
            "Loading the King James Bible text..."
        )
        self._update_navigation_buttons()

        threading.Thread(
            target=self._load_book_data,
            args=(book_key,),
            daemon=True,
        ).start()

    def _load_book_data(self, book_key: str) -> None:
        book = self.books[book_key]
        cache_path = self.cache_dir / book["filename"]

        try:
            if cache_path.exists():
                data = json.loads(cache_path.read_text(encoding="utf-8"))
            else:
                url = KJV_DATA_URL.format(filename=book["filename"])
                with urlopen(url, timeout=30) as response:
                    raw_data = response.read().decode("utf-8")

                data = json.loads(raw_data)
                cache_path.write_text(raw_data, encoding="utf-8")

            pages = self._chapters_to_pages(data)
            Clock.schedule_once(
                lambda _dt: self._finish_book_load(book_key, pages),
                0,
            )
        except (
            HTTPError,
            URLError,
            TimeoutError,
            OSError,
            json.JSONDecodeError,
            KeyError,
            TypeError,
        ) as error:
            Clock.schedule_once(
                lambda _dt, message=str(error): self._show_load_error(
                    book_key,
                    message,
                ),
                0,
            )

    @staticmethod
    def _chapters_to_pages(data: dict[str, Any]) -> list[str]:
        title = data["book"]
        pages = []

        for chapter in data["chapters"]:
            chapter_number = chapter["chapter"]
            verse_lines = [
                f"{verse['verse']}. {verse['text'].strip()}"
                for verse in chapter["verses"]
            ]
            page_text = (
                f"{title}\n\nChapter {chapter_number}\n\n"
                + "\n\n".join(verse_lines)
            )
            pages.append(page_text)

        return pages

    def _finish_book_load(
        self,
        book_key: str,
        pages: list[str],
    ) -> None:
        self.books[book_key]["pages"] = pages
        self.is_loading = False

        if self.selected_book_key == book_key:
            self._display_current_chapter()

    def _show_load_error(
        self,
        book_key: str,
        error_message: str,
    ) -> None:
        self.is_loading = False
        title = self.books[book_key]["title"]

        if self.selected_book_key == book_key:
            self._show_status_page(
                f"{title}\n\n"
                "The Bible text could not be loaded.\n\n"
                "Check your internet connection and select the book again.\n\n"
                f"Details: {error_message}"
            )
            self._update_navigation_buttons()

    def _show_status_page(self, message: str) -> None:
        self.book_area.clear_widgets()
        self.current_page = BookPage(
            page_text=message,
            page_number=0,
        )
        self.current_page.page_label.text = ""
        self.book_area.add_widget(self.current_page)

    def _display_current_chapter(self) -> None:
        self.book_area.clear_widgets()

        selected_book = self.get_current_book()
        pages = selected_book["pages"]
        page_index = selected_book["current_page_index"]

        if not pages:
            self._show_status_page("No chapters were found for this book.")
            return

        page_index = max(0, min(page_index, len(pages) - 1))
        selected_book["current_page_index"] = page_index

        self.current_page = BookPage(
            page_text=pages[page_index],
            page_number=page_index + 1,
        )
        self.book_area.add_widget(self.current_page)
        self._update_navigation_buttons()

    def _update_book_button_styles(self) -> None:
        for book_key, button in self.book_buttons.items():
            if book_key == self.selected_book_key:
                button.background_color = (0.65, 0.42, 0.18, 1)
            else:
                button.background_color = (0.35, 0.25, 0.18, 1)

    def _update_navigation_buttons(self) -> None:
        current_book = self.get_current_book()
        pages = current_book["pages"]

        if self.is_loading or not pages:
            self.previous_button.disabled = True
            self.next_button.disabled = True
            return

        page_index = current_book["current_page_index"]
        self.previous_button.disabled = page_index <= 0
        self.next_button.disabled = page_index >= len(pages) - 1

    def get_current_book(self) -> dict[str, Any]:
        return self.books[self.selected_book_key]

    def next_page(self) -> None:
        if self.is_animating or self.is_loading:
            return

        current_book = self.get_current_book()
        pages = current_book["pages"]

        if not pages:
            return

        last_page_index = len(pages) - 1
        if current_book["current_page_index"] >= last_page_index:
            return

        self._flip_page(direction="next")

    def previous_page(self) -> None:
        if self.is_animating or self.is_loading:
            return

        current_book = self.get_current_book()
        if current_book["current_page_index"] <= 0:
            return

        self._flip_page(direction="previous")

    def _flip_page(self, direction: str) -> None:
        if direction not in {"next", "previous"}:
            raise ValueError("direction must be 'next' or 'previous'")

        if self.current_page is None:
            return

        self.is_animating = True
        current_book = self.get_current_book()
        old_page = self.current_page

        if direction == "next":
            current_book["current_page_index"] += 1
            new_page_start_x = Window.width
            old_page_end_x = -Window.width
        else:
            current_book["current_page_index"] -= 1
            new_page_start_x = -Window.width
            old_page_end_x = Window.width

        page_index = current_book["current_page_index"]
        new_page = BookPage(
            page_text=current_book["pages"][page_index],
            page_number=page_index + 1,
        )
        new_page.x = new_page_start_x
        new_page.opacity = 0.2
        new_page.size_hint = (0.72, 0.76)

        self.book_area.add_widget(new_page, index=1)

        old_page_animation = (
            Animation(
                x=old_page_end_x,
                opacity=0,
                duration=PAGE_FLIP_DURATION,
                t="in_quad",
            )
            & Animation(
                size_hint=(0.66, 0.74),
                duration=PAGE_FLIP_DURATION,
                t="in_quad",
            )
        )

        new_page_animation = (
            Animation(
                x=0,
                opacity=1,
                duration=PAGE_FLIP_DURATION,
                t="out_quad",
            )
            & Animation(
                size_hint=(0.82, 0.82),
                duration=PAGE_FLIP_DURATION,
                t="out_quad",
            )
        )

        old_page_animation.bind(
            on_complete=lambda *_: self._finish_flip(
                old_page,
                new_page,
            )
        )
        old_page_animation.start(old_page)
        new_page_animation.start(new_page)

    def _finish_flip(
        self,
        old_page: BookPage,
        new_page: BookPage,
    ) -> None:
        if old_page.parent is not None:
            self.book_area.remove_widget(old_page)

        self.current_page = new_page
        self.is_animating = False
        self._update_navigation_buttons()

    def on_touch_down(self, touch: Any) -> bool:
        self.touch_start_x = touch.x
        return super().on_touch_down(touch)

    def on_touch_up(self, touch: Any) -> bool:
        swipe_distance = touch.x - self.touch_start_x
        is_in_reader_area = touch.x > Window.width * SIDEBAR_WIDTH

        if is_in_reader_area and abs(swipe_distance) > SWIPE_THRESHOLD:
            if swipe_distance < 0:
                self.next_page()
            else:
                self.previous_page()

        return super().on_touch_up(touch)


class BibleApp(App):
    """Kivy King James Bible application."""

    def build(self) -> FloatLayout:
        self.title = "King James Bible Reader"

        root = FloatLayout()

        with root.canvas.before:
            Color(0.18, 0.12, 0.08, 1)
            self.background = RoundedRectangle(
                pos=root.pos,
                size=root.size,
                radius=[0],
            )

        root.bind(
            pos=self._update_background,
            size=self._update_background,
        )

        cache_dir = Path(self.user_data_dir) / "kjv_cache"
        root.add_widget(BibleReader(cache_dir=cache_dir))

        return root

    def _update_background(
        self,
        instance: FloatLayout,
        _value: Any,
    ) -> None:
        self.background.pos = instance.pos
        self.background.size = instance.size


if __name__ == "__main__":
    BibleApp().run()
