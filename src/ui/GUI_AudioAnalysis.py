"""Panel visualisasi audio (waveform, FFT, spectrogram, perbandingan)."""

from __future__ import annotations

import logging

import matplotlib

matplotlib.use("QtAgg")

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg
from matplotlib.figure import Figure
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QTabWidget, QVBoxLayout, QWidget

from src.analysis.ANALYSIS_Spectrum import compute_spectrum
from src.analysis.ANALYSIS_PitchContour import compute_pitch_contour
from src.analysis.ANALYSIS_Spectrogram import compute_spectrogram
from src.analysis.ANALYSIS_Waveform import compute_waveform
from src.core.CORE_AudioData import AudioData

logger = logging.getLogger(__name__)

PANEL = "#1b1f26"
BACKGROUND = "#171b21"
TEXT = "#e6e9ef"
MUTED = "#9aa4b2"
BORDER = "#2a303a"
GRID = "#2a303a"
ACCENT = "#4f8cff"
ACCENT_ALT = "#ffb84d"


class VisualizationPanel(QWidget):
    """Tab Matplotlib yang mengikuti tema gelap aplikasi."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._original: AudioData | None = None
        self._processed: AudioData | None = None
        self._pitch_cache = [None, None]

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.tabs = QTabWidget()

        self._fig_wave, self._ax_wave, canvas_wave = self._make_canvas()
        self._fig_fft, self._ax_fft, canvas_fft = self._make_canvas()
        self._fig_spec, self._ax_spec, canvas_spec = self._make_canvas()
        self._ax_spec_result = None
        self._fig_cmp, self._ax_cmp, canvas_cmp = self._make_canvas()

        self.tabs.addTab(canvas_wave, "Waveform")
        self.tabs.addTab(canvas_fft, "FFT")
        self.tabs.addTab(canvas_spec, "Spectrogram")
        self.tabs.addTab(canvas_cmp, "Perbandingan")
        _, self._ax_pitch, self._canvas_pitch = self._make_canvas()
        self.tabs.addTab(self._canvas_pitch, "Kontur Pitch")
        self.tabs.currentChanged.connect(self._refresh_pitch_if_visible)

        layout.addWidget(self.tabs)
        self._draw_empty()

    @property
    def has_audio(self) -> bool:
        return self._original is not None

    def _make_canvas(self) -> tuple[Figure, object, FigureCanvasQTAgg]:
        figure = Figure(figsize=(6, 3.2), dpi=100)
        figure.patch.set_facecolor(PANEL)
        axes = figure.add_subplot(111)
        canvas = FigureCanvasQTAgg(figure)
        canvas.setMinimumHeight(260)
        return figure, axes, canvas

    def show_audio(self, audio: AudioData) -> None:
        self._original = audio
        self._processed = None
        self._pitch_cache = [None, None]
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            self._draw_waveform()
            self._draw_fft()
            self._draw_spectrogram()
            self._draw_comparison()
            self._refresh_pitch_if_visible()
        except Exception as exc:  # jangan biarkan visualisasi mematikan UI
            logger.exception("Visualisasi gagal: %s", exc)
            self._draw_message(self._ax_wave, "Visualisasi gagal dibuat.")
        finally:
            QApplication.restoreOverrideCursor()

    def set_processed(self, audio: AudioData | None) -> None:
        if self._processed is None and audio is None:
            return
        self._processed = audio
        self._pitch_cache[1] = None
        self._draw_fft()
        self._draw_spectrogram()
        self._draw_comparison()
        self._refresh_pitch_if_visible()

    def clear(self) -> None:
        self._original = None
        self._processed = None
        self._pitch_cache = [None, None]
        self._draw_empty()

    # ------------------------------------------------------------------ drawing
    def _style(self, ax, title: str, xlabel: str, ylabel: str) -> None:
        ax.clear()
        ax.set_facecolor(BACKGROUND)
        ax.figure.patch.set_facecolor(PANEL)
        ax.set_title(title, color=TEXT, fontsize=10, loc="left")
        ax.set_xlabel(xlabel, color=MUTED, fontsize=8)
        ax.set_ylabel(ylabel, color=MUTED, fontsize=8)
        ax.tick_params(colors=MUTED, labelsize=7)
        for spine in ax.spines.values():
            spine.set_color(BORDER)
        ax.set_axisbelow(True)
        ax.grid(True, color=GRID, alpha=0.35, linewidth=0.5)

    def _finish(self, ax) -> None:
        ax.figure.tight_layout(pad=1.1)
        ax.figure.canvas.draw_idle()

    def _draw_message(self, ax, text: str) -> None:
        ax.clear()
        ax.set_facecolor(BACKGROUND)
        ax.figure.patch.set_facecolor(PANEL)
        ax.set_xticks([])
        ax.set_yticks([])
        for spine in ax.spines.values():
            spine.set_color(BORDER)
        ax.text(
            0.5,
            0.5,
            text,
            transform=ax.transAxes,
            ha="center",
            va="center",
            color=MUTED,
            fontsize=10,
        )
        self._finish(ax)

    def _draw_empty(self) -> None:
        self._reset_spectrogram_layout()
        self._draw_message(self._ax_wave, "Belum ada audio")
        self._draw_message(self._ax_fft, "Belum ada audio")
        self._draw_message(self._ax_spec, "Belum ada audio")
        self._draw_message(self._ax_cmp, "Belum ada audio")
        self._draw_message(self._ax_pitch, "Belum ada audio")

    def _draw_waveform(self) -> None:
        audio = self._original
        if audio is None:
            return
        times, low, high = compute_waveform(audio.samples, audio.sample_rate)
        ax = self._ax_wave
        self._style(ax, "Waveform", "Waktu (s)", "Amplitudo")
        ax.plot(times, high, color=ACCENT, linewidth=0.7)
        ax.plot(times, low, color=ACCENT, linewidth=0.7)
        ax.fill_between(times, low, high, color=ACCENT, alpha=0.30, linewidth=0)
        peak = max(float(high.max()), float(-low.min()), 0.05)
        ax.set_xlim(0, max(audio.duration, times[-1] if len(times) else 0))
        ax.set_ylim(-peak * 1.1, peak * 1.1)
        self._finish(ax)

    def _draw_fft(self) -> None:
        audio = self._original
        if audio is None:
            return
        freqs, db = compute_spectrum(audio.samples, audio.sample_rate)
        ax = self._ax_fft
        self._style(ax, "Spektrum FFT", "Frekuensi (Hz)", "Magnitudo (dBFS)")
        ax.semilogx(freqs[1:], db[1:], color=ACCENT, linewidth=0.8, label="Asli")
        nyquist = audio.sample_rate / 2
        top = float(db.max())
        if self._processed is not None:
            result = self._processed
            out_freqs, out_db = compute_spectrum(result.samples, result.sample_rate)
            ax.semilogx(out_freqs[1:], out_db[1:], color=ACCENT_ALT, linewidth=0.8, label="Hasil")
            nyquist = max(nyquist, result.sample_rate / 2)
            top = max(top, float(out_db.max()))
            ax.legend(loc="upper right", fontsize=8, facecolor=PANEL, edgecolor=BORDER, labelcolor=TEXT)
        ax.set_xlim(20, nyquist)
        ax.set_ylim(max(min(-100.0, top - 1.0), top - 80.0), top + 5.0)
        self._finish(ax)

    def _reset_spectrogram_layout(self) -> None:
        if self._ax_spec_result is not None:
            self._ax_spec_result.remove()
            self._ax_spec_result = None
        self._ax_spec.set_subplotspec(self._fig_spec.add_gridspec(1, 1)[0])

    def _draw_spectrogram(self) -> None:
        audio = self._original
        if audio is None:
            return
        panels = [(self._ax_spec, "Asli", audio, compute_spectrogram(audio.samples, audio.sample_rate))]
        self._reset_spectrogram_layout()
        result = self._processed
        if result is not None:
            grid = self._fig_spec.add_gridspec(2, 1)
            self._ax_spec.set_subplotspec(grid[0])
            self._ax_spec_result = self._fig_spec.add_subplot(grid[1])
            panels.append((self._ax_spec_result, "Hasil", result,
                           compute_spectrogram(result.samples, result.sample_rate)))
        top = max(float(data[2].max()) for _, _, _, data in panels)
        bottom = max(min(-100.0, top - 1.0), top - 80.0)
        duration = max(clip.duration for _, _, clip, _ in panels)
        frequency_limit = min(8000, max(float(data[1][-1]) for _, _, _, data in panels))
        for ax, label, clip, (times, freqs, db) in panels:
            self._plot_spectrogram(ax, label, clip, times, freqs, db, bottom, top)
            ax.set_xlim(0, duration)
            ax.set_ylim(0, frequency_limit)
        if result is not None:
            self._ax_spec.set_xlabel("")
            self._ax_spec.tick_params(labelbottom=False)
        else:
            self._ax_spec.tick_params(labelbottom=True)
        self._finish(self._ax_spec)

    def _plot_spectrogram(self, ax, label, audio, times, freqs, db, bottom, top) -> None:
        self._style(ax, label, "Waktu (s)", "Frekuensi (Hz)")
        end = float(times[-1]) if len(times) > 1 else audio.duration
        ax.imshow(
            db,
            origin="lower",
            aspect="auto",
            extent=[float(times[0]) if len(times) else 0.0, end, 0.0, float(freqs[-1])],
            cmap="magma",
            vmin=bottom,
            vmax=top,
            interpolation="nearest",
        )

    def _draw_comparison(self) -> None:
        ax = self._ax_cmp
        self._style(ax, "Perbandingan", "Waktu (s)", "Amplitudo")

        if self._original is None:
            self._draw_message(ax, "Belum ada audio")
            return

        times, low, high = compute_waveform(self._original.samples, self._original.sample_rate)
        peak = max(float(high.max()), float(-low.min()), 0.05)

        handles = []
        if self._processed is not None:
            ptimes, plow, phigh = compute_waveform(
                self._processed.samples, self._processed.sample_rate
            )
            result_line, = ax.plot(
                ptimes, phigh, color=ACCENT_ALT, linewidth=0.7, label="Hasil"
            )
            ax.plot(ptimes, plow, color=ACCENT_ALT, linewidth=0.7)
            peak = max(peak, float(phigh.max()), float(-plow.min()))
            handles.append(result_line)

        # Asli digambar terakhir agar tetap terlihat di atas hasil yang lebih keras.
        original_line, = ax.plot(times, high, color=ACCENT, linewidth=0.9, label="Asli")
        ax.plot(times, low, color=ACCENT, linewidth=0.9)
        handles.append(original_line)

        if self._processed is not None:
            ax.legend(
                handles=handles,
                loc="upper right",
                fontsize=8,
                facecolor=PANEL,
                edgecolor=BORDER,
                labelcolor=TEXT,
            )
        else:
            ax.text(
                0.02,
                0.95,
                "Hasil proses belum tersedia",
                transform=ax.transAxes,
                ha="left",
                va="top",
                color=MUTED,
                fontsize=8,
                bbox=dict(facecolor=PANEL, edgecolor=BORDER, boxstyle="round,pad=0.35"),
            )

        ax.set_xlim(0, max(self._original.duration, times[-1] if len(times) else 0))
        ax.set_ylim(-peak * 1.1, peak * 1.1)
        self._finish(ax)


    def _refresh_pitch_if_visible(self) -> None:
        if self.tabs.currentWidget() is not self._canvas_pitch:
            return
        ax = self._ax_pitch
        if self._original is None:
            self._draw_message(ax, "Belum ada audio")
            return
        self._style(ax, "Kontur pitch (F0)", "Waktu (s)", "Pitch (Hz)")
        clips = (self._original, self._processed)
        labels = ("Asli", "Hasil")
        colors = (ACCENT, ACCENT_ALT)
        try:
            for index, (clip, label, color) in enumerate(zip(clips, labels, colors)):
                if clip is None:
                    continue
                if self._pitch_cache[index] is None:
                    self._pitch_cache[index] = compute_pitch_contour(clip)
                times, pitch = self._pitch_cache[index]
                ax.plot(times, pitch, color=color, linewidth=1, marker=".", markersize=2, label=label)
        except Exception:
            logger.exception("Kontur pitch gagal dibuat")
            self._draw_message(ax, "Kontur pitch gagal dibuat.")
            return
        if not any((line.get_ydata() > 0).any() for line in ax.lines):
            self._draw_message(ax, "Nada suara belum terdeteksi.")
            return
        ax.set_xlim(0, max(clip.duration for clip in clips if clip is not None))
        ax.legend(loc="upper right", fontsize=8, facecolor=PANEL, edgecolor=BORDER, labelcolor=TEXT)
        self._finish(ax)
