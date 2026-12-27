"""Compact, warm-styled mini-game panels for TinyTufan."""

from __future__ import annotations

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from tinytufan.games.logic import (
    CatchMeGame,
    GuessMyNumber,
    RockPaperScissors,
    RpsChoice,
)
from tinytufan.ui.speech_bubble import choose_bilingual_font

_PANEL_STYLE = (
    "QDialog { background: #FFF8EE; color: #3B2416; }"
    "QPushButton { background: #E58A3E; color: #FFFFFF; border: none; border-radius: 8px; padding: 6px 12px; font-weight: 600; }"
    "QPushButton:hover { background: #D2762B; }"
    "QSpinBox { background: #FFFFFF; border: 1.5px solid #D7A06A; border-radius: 6px; padding: 4px; }"
)


class RpsDialog(QDialog):
    """Rock Paper Scissors mini-game panel with score tracking and reset."""

    message_emitted = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Rock Paper Scissors")
        self.setFixedWidth(330)
        self.setStyleSheet(_PANEL_STYLE)
        self._game = RockPaperScissors()
        font = choose_bilingual_font(10)

        self._score = QLabel("You 0 — 0 Tufan  (Draws: 0)", self)
        self._score.setFont(font)
        self._result = QLabel("Pick your move!", self)
        self._result.setFont(font)
        self._result.setWordWrap(True)

        row = QHBoxLayout()
        for choice, label in (
            (RpsChoice.ROCK, "Rock"),
            (RpsChoice.PAPER, "Paper"),
            (RpsChoice.SCISSORS, "Scissors"),
        ):
            btn = QPushButton(label, self)
            btn.clicked.connect(lambda _=False, c=choice: self._play(c))
            row.addWidget(btn)

        footer = QHBoxLayout()
        reset_btn = QPushButton("Reset Score", self)
        reset_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        reset_btn.clicked.connect(self._reset)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        close_btn.clicked.connect(self.close)
        footer.addWidget(reset_btn)
        footer.addStretch()
        footer.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self._score)
        layout.addWidget(self._result)
        layout.addLayout(row)
        layout.addLayout(footer)

    def _update_score(self) -> None:
        self._score.setText(
            f"You {self._game.player_score} — {self._game.tufan_score} Tufan  (Draws: {self._game.draws})"
        )

    def _play(self, choice: RpsChoice) -> None:
        rnd = self._game.play(choice)
        self._update_score()
        self._result.setText(f"{rnd.message_en}\n{rnd.message_bn}")
        self.message_emitted.emit(rnd.message_en, rnd.message_bn)

    def _reset(self) -> None:
        self._game.reset()
        self._update_score()
        self._result.setText("Score reset! Pick your move.")


class GuessNumberDialog(QDialog):
    """Guess My Number (1-100) panel with hints, attempt counter, win/loss, and restart."""

    message_emitted = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Guess My Number")
        self.setFixedWidth(330)
        self.setStyleSheet(_PANEL_STYLE)
        self._game = GuessMyNumber()
        font = choose_bilingual_font(10)

        self._status = QLabel(
            f"Pick a number from 1 to 100 ({self._game.max_attempts} tries).", self
        )
        self._status.setFont(font)
        self._status.setWordWrap(True)

        self._spin = QSpinBox(self)
        self._spin.setRange(1, 100)
        self._spin.setValue(50)

        guess_btn = QPushButton("Guess", self)
        guess_btn.clicked.connect(self._on_guess)
        reset_btn = QPushButton("New Game", self)
        reset_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        reset_btn.clicked.connect(self._on_reset)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        close_btn.clicked.connect(self.close)

        row = QHBoxLayout()
        row.addWidget(self._spin)
        row.addWidget(guess_btn)
        row.addWidget(reset_btn)

        footer = QHBoxLayout()
        footer.addStretch()
        footer.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self._status)
        layout.addLayout(row)
        layout.addLayout(footer)

    def _on_guess(self) -> None:
        res = self._game.guess(self._spin.value())
        self._status.setText(f"{res.message_en}\n{res.message_bn}")
        self.message_emitted.emit(res.message_en, res.message_bn)

    def _on_reset(self) -> None:
        self._game.reset()
        self._status.setText(
            f"New number ready! Pick 1 to 100 ({self._game.max_attempts} tries)."
        )


class CatchMeDialog(QDialog):
    """Control panel for the 30-second cursor-dodging Catch Me game."""

    start_requested = Signal()
    stop_requested = Signal()

    def __init__(self, game: CatchMeGame, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Catch Me! (30s)")
        self.setFixedWidth(300)
        self.setStyleSheet(_PANEL_STYLE)
        self._game = game
        font = choose_bilingual_font(10)

        self._status = QLabel(
            f"Catch Tufan {game.target_catches} times in {int(game.duration_seconds)}s!", self
        )
        self._status.setFont(font)
        self._status.setWordWrap(True)

        self._start_btn = QPushButton("Start / Restart", self)
        self._start_btn.clicked.connect(self._on_start)
        self._stop_btn = QPushButton("Stop", self)
        self._stop_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        self._stop_btn.clicked.connect(self._on_stop)
        close_btn = QPushButton("Close", self)
        close_btn.setStyleSheet("background: #C9B29B; color: #3B2416;")
        close_btn.clicked.connect(self.close)

        row = QHBoxLayout()
        row.addWidget(self._start_btn)
        row.addWidget(self._stop_btn)
        row.addWidget(close_btn)

        layout = QVBoxLayout(self)
        layout.addWidget(self._status)
        layout.addLayout(row)

    def refresh_status(self, message: str | None = None) -> None:
        if message:
            self._status.setText(message)
        elif self._game.active:
            secs = int(round(self._game.time_left))
            self._status.setText(
                f"Catches: {self._game.catches} / {self._game.target_catches}   |   Time: {secs}s"
            )
        elif self._game.outcome == "won":
            self._status.setText("You caught Tufan! Press Start / Restart to play again.")
        elif self._game.outcome == "lost":
            self._status.setText("Time's up! Tufan escaped. Try again?")
        else:
            self._status.setText(
                f"Catch Tufan {self._game.target_catches} times in {int(self._game.duration_seconds)}s!"
            )

    def _on_start(self) -> None:
        self.start_requested.emit()
        self.refresh_status()

    def _on_stop(self) -> None:
        self.stop_requested.emit()
        self.refresh_status("Paused. Press Start / Restart to play again.")
