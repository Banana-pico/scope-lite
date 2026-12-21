"""Settings dialog for language, capture format, audio recording, zoom export, and save dir."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
)

from scopelite.camera.discovery import AudioDeviceInfo, list_audio_inputs
from scopelite.config import AppConfig
from scopelite.i18n import tr
from scopelite.recording.audio import find_ffmpeg


class SettingsDialog(QDialog):
    """Modal dialog for editing ScopeLite preferences."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        lang = config.language
        self.setWindowTitle(tr(lang, "dlg_settings_title"))
        self.setMinimumWidth(480)
        self._config = config
        self._audio_devices: list[AudioDeviceInfo] = list_audio_inputs()

        layout = QVBoxLayout(self)
        layout.setSpacing(12)
        form = QFormLayout()
        form.setSpacing(10)

        # Language
        self._lang_combo = QComboBox()
        self._lang_combo.addItem("日本語", "ja")
        self._lang_combo.addItem("English", "en")
        l_idx = self._lang_combo.findData(config.language)
        if l_idx >= 0:
            self._lang_combo.setCurrentIndex(l_idx)
        form.addRow(tr(lang, "dlg_lang"), self._lang_combo)

        # Theme mode
        self._theme_combo = QComboBox()
        self._theme_combo.addItem(tr(lang, "theme_system"), "system")
        self._theme_combo.addItem(tr(lang, "theme_dark"), "dark")
        self._theme_combo.addItem(tr(lang, "theme_light"), "light")
        t_idx = self._theme_combo.findData(config.theme_mode)
        if t_idx >= 0:
            self._theme_combo.setCurrentIndex(t_idx)
        form.addRow(tr(lang, "theme_label"), self._theme_combo)

        # Save directory
        dir_row = QHBoxLayout()
        self._save_dir_edit = QLineEdit(config.save_dir)
        browse_btn = QPushButton(tr(lang, "dlg_browse"))
        browse_btn.clicked.connect(self._browse_save_dir)
        dir_row.addWidget(self._save_dir_edit)
        dir_row.addWidget(browse_btn)
        form.addRow(tr(lang, "dlg_save_dir"), dir_row)

        # Still image format
        self._format_combo = QComboBox()
        self._format_combo.addItem(tr(lang, "dlg_fmt_png"), "png")
        self._format_combo.addItem(tr(lang, "dlg_fmt_jpg"), "jpg")
        idx = self._format_combo.findData(config.image_format)
        if idx >= 0:
            self._format_combo.setCurrentIndex(idx)
        form.addRow(tr(lang, "dlg_img_fmt"), self._format_combo)

        # JPG quality
        self._jpg_quality_spin = QSpinBox()
        self._jpg_quality_spin.setRange(10, 100)
        self._jpg_quality_spin.setValue(config.jpg_quality)
        self._jpg_quality_spin.setSuffix(" %")
        form.addRow(tr(lang, "dlg_jpg_quality"), self._jpg_quality_spin)

        # Apply zoom to capture
        self._apply_zoom_check = QCheckBox(tr(lang, "dlg_apply_zoom"))
        self._apply_zoom_check.setChecked(config.apply_zoom_to_capture)
        form.addRow("", self._apply_zoom_check)

        # Shutter sound
        self._shutter_sound_check = QCheckBox(tr(lang, "dlg_shutter_check"))
        self._shutter_sound_check.setChecked(config.shutter_sound)
        form.addRow(tr(lang, "dlg_shutter_sound"), self._shutter_sound_check)

        # Audio recording toggle
        self._record_audio_check = QCheckBox(tr(lang, "dlg_audio_check"))
        self._record_audio_check.setChecked(config.record_audio)
        self._record_audio_check.toggled.connect(self._update_audio_controls)
        form.addRow(tr(lang, "dlg_audio_rec"), self._record_audio_check)

        # Audio input device selector
        self._audio_combo = QComboBox()
        self._audio_combo.addItem(tr(lang, "dlg_audio_auto"), "")
        for dev in self._audio_devices:
            self._audio_combo.addItem(f"{dev.name} ({dev.channels}ch)", dev.name)
        audio_idx = self._audio_combo.findData(config.audio_device_name)
        if audio_idx >= 0:
            self._audio_combo.setCurrentIndex(audio_idx)
        form.addRow(tr(lang, "dlg_audio_dev"), self._audio_combo)

        # FFmpeg availability note
        ffmpeg_note = tr(lang, "dlg_ffmpeg_ok") if find_ffmpeg() else tr(lang, "dlg_ffmpeg_missing")
        note_label = QLabel(ffmpeg_note)
        note_label.setWordWrap(True)
        note_label.setStyleSheet("color: #94a3b8; font-size: 11px;")
        form.addRow("", note_label)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self._update_audio_controls(self._record_audio_check.isChecked())

    def _browse_save_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self,
            tr(self._config.language, "dlg_choose_dir"),
            self._save_dir_edit.text(),
        )
        if chosen:
            self._save_dir_edit.setText(chosen)

    def _update_audio_controls(self, enabled: bool) -> None:
        self._audio_combo.setEnabled(enabled)

    def apply_to_config(self, config: AppConfig) -> None:
        """Write dialog values back into the given AppConfig instance."""
        config.language = str(self._lang_combo.currentData())
        config.theme_mode = str(self._theme_combo.currentData())
        config.save_dir = self._save_dir_edit.text().strip() or config.save_dir
        config.image_format = str(self._format_combo.currentData())
        config.jpg_quality = int(self._jpg_quality_spin.value())
        config.apply_zoom_to_capture = self._apply_zoom_check.isChecked()
        config.shutter_sound = self._shutter_sound_check.isChecked()
        config.record_audio = self._record_audio_check.isChecked()
        config.audio_device_name = str(self._audio_combo.currentData())
        config.normalized()
