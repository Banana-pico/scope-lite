"""Dialog for configuring and launching a timelapse capture session."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QSpinBox,
    QVBoxLayout,
)

from scopelite.config import AppConfig
from scopelite.i18n import tr


class TimelapseDialog(QDialog):
    """Modal dialog for timelapse interval, max frame count, and video export."""

    def __init__(self, config: AppConfig, parent=None) -> None:
        super().__init__(parent)
        lang = config.language
        self.setWindowTitle(tr(lang, "dlg_tl_title"))
        self.setMinimumWidth(380)

        layout = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._interval_spin = QDoubleSpinBox()
        self._interval_spin.setRange(0.5, 86400.0)
        self._interval_spin.setDecimals(1)
        self._interval_spin.setSingleStep(1.0)
        self._interval_spin.setValue(config.timelapse_interval_sec)
        form.addRow(tr(lang, "dlg_tl_interval"), self._interval_spin)

        self._max_spin = QSpinBox()
        self._max_spin.setRange(0, 100000)
        self._max_spin.setSingleStep(10)
        self._max_spin.setValue(config.timelapse_max_frames)
        form.addRow(tr(lang, "dlg_tl_max"), self._max_spin)

        self._video_check = QCheckBox(tr(lang, "dlg_tl_video"))
        self._video_check.setChecked(config.timelapse_make_video)
        form.addRow("", self._video_check)

        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def apply_to_config(self, config: AppConfig) -> None:
        config.timelapse_interval_sec = float(self._interval_spin.value())
        config.timelapse_max_frames = int(self._max_spin.value())
        config.timelapse_make_video = self._video_check.isChecked()
        config.normalized()
