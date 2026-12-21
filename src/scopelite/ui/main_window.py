"""Main window for ScopeLite USB Microscope Viewer."""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QCloseEvent, QImage, QKeySequence, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QAbstractSpinBox,
    QApplication,
    QButtonGroup,
    QCheckBox,
    QComboBox,
    QDoubleSpinBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from scopelite import __version__
from scopelite.camera.capture import CameraCaptureThread
from scopelite.camera.discovery import (
    AudioDeviceInfo,
    CameraInfo,
    list_audio_inputs,
    list_cameras,
)
from scopelite.config import AppConfig
from scopelite.i18n import tr
from scopelite.processing.overlay import render_overlays_on_frame
from scopelite.processing.transform import (
    apply_digital_zoom,
    apply_image_adjustments,
    apply_orientation,
)
from scopelite.recording.snapshot import save_snapshot
from scopelite.recording.sound import play_shutter_sound
from scopelite.recording.timelapse import TimelapseSession
from scopelite.recording.video import VideoRecorder
from scopelite.ui.gallery_strip import VIDEO_EXTS, GalleryStripWidget
from scopelite.ui.image_viewer_dialog import ImageViewerDialog
from scopelite.ui.preview_widget import PreviewWidget
from scopelite.ui.settings_dialog import SettingsDialog
from scopelite.ui.theme import apply_theme
from scopelite.ui.timelapse_dialog import TimelapseDialog

ANNOTATION_COLORS: list[tuple[str, tuple[int, int, int]]] = [
    ("#ef4444", (68, 68, 239)),  # Red
    ("#eab308", (8, 179, 234)),  # Yellow
    ("#22d3ee", (238, 211, 34)),  # Cyan
    ("#22c55e", (94, 197, 34)),  # Green
    ("#ffffff", (255, 255, 255)),  # White
]


class MainWindow(QMainWindow):
    """Single-window USB microscope viewer with themes, JA/EN, and measurement tools."""

    def __init__(self, config: AppConfig | None = None) -> None:
        super().__init__()
        self.setWindowTitle("ScopeLite")
        self.resize(1260, 780)

        self._config = config or AppConfig.load()
        self._cameras: list[CameraInfo] = []
        self._capture_thread: CameraCaptureThread | None = None
        self._latest_processed_frame: np.ndarray | None = None
        self._current_width: int = 0
        self._current_height: int = 0
        self._current_fps: float = 30.0
        self._is_connected: bool = False
        self._preview_fullscreen: bool = False
        self._recorder = VideoRecorder()
        self._timelapse = TimelapseSession()

        self._rec_timer = QTimer(self)
        self._rec_timer.setInterval(250)
        self._rec_timer.timeout.connect(self._update_recording_indicator)

        self._tl_timer = QTimer(self)
        self._tl_timer.timeout.connect(self._on_timelapse_tick)

        self._build_ui()
        self._register_shortcuts()
        self._restore_window_geometry()
        self._sync_ui_from_config()
        self._apply_translations()
        self._apply_current_theme()

        qapp = QApplication.instance()
        if isinstance(qapp, QApplication):
            qapp.styleHints().colorSchemeChanged.connect(self._on_system_color_scheme_changed)

        QTimer.singleShot(0, self.refresh_cameras)

    def _t(self, key: str, **kwargs: object) -> str:
        return tr(self._config.language, key, **kwargs)

    # ------------------------------------------------------------------
    # UI Construction
    # ------------------------------------------------------------------
    @staticmethod
    def _make_card(title_label: QLabel) -> tuple[QFrame, QVBoxLayout]:
        card = QFrame()
        card.setObjectName("SideCard")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(10, 8, 10, 10)
        layout.setSpacing(6)
        title_label.setObjectName("CardTitle")
        layout.addWidget(title_label)
        return card, layout

    def _build_ui(self) -> None:
        central = QWidget(self)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # ---- Top Header Bar ----
        self._header_bar = QFrame(self)
        self._header_bar.setObjectName("HeaderBar")
        self._header_bar.setFixedHeight(52)
        header_layout = QHBoxLayout(self._header_bar)
        header_layout.setContentsMargins(16, 6, 18, 6)
        header_layout.setSpacing(10)

        accent = QFrame()
        accent.setFixedSize(4, 32)
        accent.setStyleSheet("background-color: #2563eb; border-radius: 2px;")
        header_layout.addWidget(accent)

        logo_label = QLabel()
        logo_label.setFixedSize(32, 32)
        logo_path = self._resolve_icon_png()
        if logo_path.exists():
            pix = QPixmap(str(logo_path)).scaled(
                32, 32, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
            )
            logo_label.setPixmap(pix)
            header_layout.addWidget(logo_label)

        title_col = QVBoxLayout()
        title_col.setSpacing(0)
        app_title = QLabel("ScopeLite")
        app_title.setObjectName("AppTitle")
        self._subtitle_label = QLabel()
        self._subtitle_label.setObjectName("AppSubtitle")
        title_col.addWidget(app_title)
        title_col.addWidget(self._subtitle_label)
        header_layout.addLayout(title_col)
        header_layout.addStretch(1)

        version_badge = QLabel(f"v{__version__}")
        version_badge.setObjectName("VersionBadge")
        header_layout.addWidget(version_badge)
        outer.addWidget(self._header_bar)

        # ---- Main Content Area ----
        body = QWidget(self)
        body_layout = QHBoxLayout(body)
        body_layout.setContentsMargins(10, 8, 10, 8)
        body_layout.setSpacing(10)

        # Left column: Preview + collapsible filmstrip gallery
        left_col = QVBoxLayout()
        left_col.setContentsMargins(0, 0, 0, 0)
        left_col.setSpacing(8)

        preview_frame = QFrame(self)
        preview_frame.setObjectName("PreviewFrame")
        pf_layout = QVBoxLayout(preview_frame)
        pf_layout.setContentsMargins(4, 4, 4, 4)
        self._preview = PreviewWidget(self)
        self._preview.zoom_changed.connect(self._on_zoom_changed)
        self._preview.calibration_measured.connect(self._on_calibration_measured)
        self._preview.text_requested.connect(self._on_text_requested)
        pf_layout.addWidget(self._preview)
        left_col.addWidget(preview_frame, stretch=1)

        self._gallery_strip = GalleryStripWidget(
            lang=self._config.language,
            expanded=self._config.gallery_expanded,
            parent=self,
        )
        self._gallery_strip.item_opened.connect(self._on_gallery_item_opened)
        self._gallery_strip.copy_requested.connect(self._copy_gallery_image_to_clipboard)
        self._gallery_strip.reveal_requested.connect(self._reveal_in_explorer)
        self._gallery_strip.delete_requested.connect(self._delete_gallery_file)
        self._gallery_strip.expanded_changed.connect(self._on_gallery_expanded_changed)
        left_col.addWidget(self._gallery_strip)

        body_layout.addLayout(left_col, stretch=1)

        # Right: Tabbed Sidebar (Basic / Tools)
        self._sidebar_tabs = QTabWidget(self)
        self._sidebar_tabs.setFixedWidth(322)
        self._sidebar_tabs.addTab(self._build_basic_tab(), "")
        self._sidebar_tabs.addTab(self._build_tools_tab(), "")
        body_layout.addWidget(self._sidebar_tabs)
        outer.addWidget(body, stretch=1)

        # ---- Bottom Footer Bar ----
        self._footer_bar = QFrame(self)
        self._footer_bar.setObjectName("FooterBar")
        self._footer_bar.setFixedHeight(34)
        footer_layout = QHBoxLayout(self._footer_bar)
        footer_layout.setContentsMargins(14, 4, 14, 4)
        footer_layout.setSpacing(10)

        self._status_pill = QLabel()
        self._status_pill.setObjectName("StatusPill")
        self._set_pill_state("wait")
        footer_layout.addWidget(self._status_pill)

        self._footer_status = QLabel()
        self._footer_status.setObjectName("FooterStatus")
        footer_layout.addWidget(self._footer_status)

        footer_layout.addStretch(1)

        self._shortcuts_label = QLabel()
        self._shortcuts_label.setObjectName("ShortcutsHint")
        footer_layout.addWidget(self._shortcuts_label)

        outer.addWidget(self._footer_bar)
        self.setCentralWidget(central)

    def _wrap_scroll(self, widget: QWidget) -> QScrollArea:
        scroll = QScrollArea(self)
        scroll.setObjectName("SidebarScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        widget.setObjectName("ScrollInner")
        scroll.setWidget(widget)
        return scroll

    def _build_basic_tab(self) -> QScrollArea:
        inner = QWidget()
        side_layout = QVBoxLayout(inner)
        side_layout.setContentsMargins(0, 0, 2, 0)
        side_layout.setSpacing(8)

        # Card 1: Language & Theme
        self._lang_card_title = QLabel()
        lang_card, lang_layout = self._make_card(self._lang_card_title)
        lang_theme_row = QHBoxLayout()
        lang_theme_row.setSpacing(6)
        self._lang_combo = QComboBox()
        self._lang_combo.addItem("日本語", "ja")
        self._lang_combo.addItem("English", "en")
        self._lang_combo.currentIndexChanged.connect(self._on_language_changed)
        self._theme_combo = QComboBox()
        self._theme_combo.addItem("", "system")
        self._theme_combo.addItem("", "dark")
        self._theme_combo.addItem("", "light")
        self._theme_combo.currentIndexChanged.connect(self._on_theme_changed)
        lang_theme_row.addWidget(self._lang_combo, stretch=1)
        lang_theme_row.addWidget(self._theme_combo, stretch=1)
        lang_layout.addLayout(lang_theme_row)
        side_layout.addWidget(lang_card)

        # Card 2: Camera
        self._cam_card_title = QLabel()
        cam_card, cam_layout = self._make_card(self._cam_card_title)

        cam_row = QHBoxLayout()
        cam_row.setSpacing(6)
        self._camera_combo = QComboBox()
        self._camera_combo.currentIndexChanged.connect(self._on_camera_selected)
        self._refresh_btn = QPushButton()
        self._refresh_btn.setFixedWidth(68)
        self._refresh_btn.clicked.connect(self.refresh_cameras)
        cam_row.addWidget(self._camera_combo, stretch=1)
        cam_row.addWidget(self._refresh_btn)
        cam_layout.addLayout(cam_row)

        self._resolution_combo = QComboBox()
        self._resolution_combo.currentIndexChanged.connect(self._on_resolution_selected)
        cam_layout.addWidget(self._resolution_combo)
        side_layout.addWidget(cam_card)

        # Card 3: Capture
        self._cap_card_title = QLabel()
        cap_card, cap_layout = self._make_card(self._cap_card_title)

        snap_row = QHBoxLayout()
        snap_row.setSpacing(6)
        self._snap_btn = QPushButton()
        self._snap_btn.clicked.connect(self._capture_snapshot)
        self._fmt_jpg_btn = QPushButton("JPG")
        self._fmt_jpg_btn.setCheckable(True)
        self._fmt_jpg_btn.setProperty("segmented", True)
        self._fmt_jpg_btn.setFixedWidth(54)
        self._fmt_png_btn = QPushButton("PNG")
        self._fmt_png_btn.setCheckable(True)
        self._fmt_png_btn.setProperty("segmented", True)
        self._fmt_png_btn.setFixedWidth(54)
        self._fmt_group = QButtonGroup(self)
        self._fmt_group.setExclusive(True)
        self._fmt_group.addButton(self._fmt_jpg_btn)
        self._fmt_group.addButton(self._fmt_png_btn)
        self._fmt_jpg_btn.clicked.connect(lambda: self._set_image_format("jpg"))
        self._fmt_png_btn.clicked.connect(lambda: self._set_image_format("png"))
        snap_row.addWidget(self._snap_btn, stretch=1)
        snap_row.addWidget(self._fmt_jpg_btn)
        snap_row.addWidget(self._fmt_png_btn)
        cap_layout.addLayout(snap_row)

        rec_row = QHBoxLayout()
        rec_row.setSpacing(6)
        self._record_btn = QPushButton()
        self._record_btn.setObjectName("RecordButton")
        self._record_btn.clicked.connect(self._toggle_recording)
        self._audio_off_btn = QPushButton()
        self._audio_off_btn.setCheckable(True)
        self._audio_off_btn.setProperty("segmented", True)
        self._audio_off_btn.setFixedWidth(54)
        self._audio_on_btn = QPushButton()
        self._audio_on_btn.setCheckable(True)
        self._audio_on_btn.setProperty("segmented", True)
        self._audio_on_btn.setFixedWidth(54)
        self._audio_group = QButtonGroup(self)
        self._audio_group.setExclusive(True)
        self._audio_group.addButton(self._audio_off_btn)
        self._audio_group.addButton(self._audio_on_btn)
        self._audio_off_btn.clicked.connect(lambda: self._set_record_audio(False))
        self._audio_on_btn.clicked.connect(lambda: self._set_record_audio(True))
        rec_row.addWidget(self._record_btn, stretch=1)
        rec_row.addWidget(self._audio_off_btn)
        rec_row.addWidget(self._audio_on_btn)
        cap_layout.addLayout(rec_row)

        folder_row = QHBoxLayout()
        folder_row.setSpacing(6)
        self._open_folder_btn = QPushButton()
        self._open_folder_btn.clicked.connect(self._open_save_dir)
        self._choose_folder_btn = QPushButton()
        self._choose_folder_btn.clicked.connect(self._choose_save_dir)
        folder_row.addWidget(self._open_folder_btn)
        folder_row.addWidget(self._choose_folder_btn)
        cap_layout.addLayout(folder_row)

        action_row = QHBoxLayout()
        action_row.setSpacing(6)
        self._copy_btn = QPushButton()
        self._copy_btn.clicked.connect(self._copy_live_frame_to_clipboard)
        self._fullscreen_btn = QPushButton()
        self._fullscreen_btn.clicked.connect(self._toggle_preview_fullscreen)
        action_row.addWidget(self._copy_btn)
        action_row.addWidget(self._fullscreen_btn)
        cap_layout.addLayout(action_row)
        side_layout.addWidget(cap_card)

        # Card 4: Image Zoom
        self._zoom_card_title = QLabel()
        zoom_card, zoom_layout = self._make_card(self._zoom_card_title)
        slider_row = QHBoxLayout()
        slider_row.setSpacing(6)
        zoom_out_btn = QPushButton("−")
        zoom_out_btn.setFixedWidth(30)
        zoom_out_btn.clicked.connect(self._preview.zoom_out)
        self._zoom_slider = QSlider(Qt.Orientation.Horizontal)
        self._zoom_slider.setRange(100, 800)
        self._zoom_slider.setSingleStep(25)
        self._zoom_slider.setValue(100)
        self._zoom_slider.valueChanged.connect(self._on_zoom_slider_changed)
        zoom_in_btn = QPushButton("＋")
        zoom_in_btn.setFixedWidth(30)
        zoom_in_btn.clicked.connect(self._preview.zoom_in)
        slider_row.addWidget(zoom_out_btn)
        slider_row.addWidget(self._zoom_slider, stretch=1)
        slider_row.addWidget(zoom_in_btn)
        zoom_layout.addLayout(slider_row)

        self._zoom_reset_btn = QPushButton()
        self._zoom_reset_btn.clicked.connect(self._preview.reset_zoom)
        zoom_layout.addWidget(self._zoom_reset_btn)
        side_layout.addWidget(zoom_card)

        # Card 5: View (Mirror / Flip / 90° Rotation + Arbitrary Fine Rotation)
        self._view_card_title = QLabel()
        view_card, view_layout = self._make_card(self._view_card_title)

        flip_row = QHBoxLayout()
        self._flip_h_check = QCheckBox()
        self._flip_h_check.toggled.connect(self._on_flip_h_toggled)
        self._flip_v_check = QCheckBox()
        self._flip_v_check.toggled.connect(self._on_flip_v_toggled)
        flip_row.addWidget(self._flip_h_check)
        flip_row.addWidget(self._flip_v_check)
        view_layout.addLayout(flip_row)

        self._quick_scale_bar_check = QCheckBox()
        self._quick_scale_bar_check.toggled.connect(self._on_scale_bar_toggled)
        view_layout.addWidget(self._quick_scale_bar_check)

        # Unified rotation (0/90/180/270 presets + 0..360° slider)
        rot_header = QHBoxLayout()
        self._rot_label = QLabel()
        self._rot_label.setObjectName("FieldLabel")
        self._rot_val = QLabel("0°")
        self._rot_val.setObjectName("FieldLabel")
        rot_header.addWidget(self._rot_label)
        rot_header.addStretch(1)
        rot_header.addWidget(self._rot_val)
        view_layout.addLayout(rot_header)

        rot_row = QHBoxLayout()
        rot_row.setSpacing(6)
        self._rot_buttons: dict[int, QPushButton] = {}
        for deg in (0, 90, 180, 270):
            btn = QPushButton(f"{deg}°")
            btn.setCheckable(True)
            btn.setProperty("segmented", True)
            btn.clicked.connect(lambda _checked=False, d=deg: self._set_rotation(d))
            self._rot_buttons[deg] = btn
            rot_row.addWidget(btn)
        view_layout.addLayout(rot_row)

        self._rot_slider = QSlider(Qt.Orientation.Horizontal)
        self._rot_slider.setRange(0, 360)
        self._rot_slider.setSingleStep(1)
        self._rot_slider.setPageStep(15)
        self._rot_slider.setValue(0)
        self._rot_slider.valueChanged.connect(self._on_rotation_slider_changed)
        view_layout.addWidget(self._rot_slider)

        # Base tilt correction (-45.0° .. +45.0°, 0.1° step)
        self._tilt_label = QLabel()
        self._tilt_label.setObjectName("FieldLabel")
        view_layout.addWidget(self._tilt_label)

        tilt_row = QHBoxLayout()
        tilt_row.setSpacing(6)
        self._tilt_dec_btn = QPushButton("−")
        self._tilt_dec_btn.setFixedWidth(36)
        self._tilt_dec_btn.setAutoRepeat(True)
        self._tilt_dec_btn.setAutoRepeatDelay(300)
        self._tilt_dec_btn.setAutoRepeatInterval(60)
        self._tilt_dec_btn.clicked.connect(lambda: self._step_tilt_correction(-0.1))

        self._tilt_spin = QDoubleSpinBox()
        self._tilt_spin.setButtonSymbols(QAbstractSpinBox.ButtonSymbols.NoButtons)
        self._tilt_spin.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._tilt_spin.setRange(-45.0, 45.0)
        self._tilt_spin.setSingleStep(0.1)
        self._tilt_spin.setDecimals(1)
        self._tilt_spin.setSuffix("°")
        self._tilt_spin.setValue(0.0)
        self._tilt_spin.valueChanged.connect(self._on_tilt_correction_changed)

        self._tilt_inc_btn = QPushButton("+")
        self._tilt_inc_btn.setFixedWidth(36)
        self._tilt_inc_btn.setAutoRepeat(True)
        self._tilt_inc_btn.setAutoRepeatDelay(300)
        self._tilt_inc_btn.setAutoRepeatInterval(60)
        self._tilt_inc_btn.clicked.connect(lambda: self._step_tilt_correction(0.1))

        self._tilt_reset_btn = QPushButton("0°")
        self._tilt_reset_btn.setFixedWidth(44)
        self._tilt_reset_btn.clicked.connect(lambda: self._tilt_spin.setValue(0.0))

        tilt_row.addWidget(self._tilt_dec_btn)
        tilt_row.addWidget(self._tilt_spin, stretch=1)
        tilt_row.addWidget(self._tilt_inc_btn)
        tilt_row.addWidget(self._tilt_reset_btn)
        view_layout.addLayout(tilt_row)
        side_layout.addWidget(view_card)

        # Settings button
        self._settings_btn = QPushButton()
        self._settings_btn.setMinimumHeight(32)
        self._settings_btn.clicked.connect(self._open_settings)
        side_layout.addWidget(self._settings_btn)

        side_layout.addStretch(1)
        return self._wrap_scroll(inner)

    def _build_tools_tab(self) -> QScrollArea:
        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(0, 0, 2, 0)
        layout.setSpacing(8)

        # Card 1: Image Adjustments (Brightness / Contrast / Saturation)
        self._adj_card_title = QLabel()
        adj_card, adj_layout = self._make_card(self._adj_card_title)

        self._bright_label = QLabel()
        self._bright_label.setObjectName("FieldLabel")
        self._bright_slider = QSlider(Qt.Orientation.Horizontal)
        self._bright_slider.setRange(-100, 100)
        self._bright_slider.valueChanged.connect(self._on_adjustments_changed)
        adj_layout.addWidget(self._bright_label)
        adj_layout.addWidget(self._bright_slider)

        self._contrast_label = QLabel()
        self._contrast_label.setObjectName("FieldLabel")
        self._contrast_slider = QSlider(Qt.Orientation.Horizontal)
        self._contrast_slider.setRange(-100, 100)
        self._contrast_slider.valueChanged.connect(self._on_adjustments_changed)
        adj_layout.addWidget(self._contrast_label)
        adj_layout.addWidget(self._contrast_slider)

        self._sat_label = QLabel()
        self._sat_label.setObjectName("FieldLabel")
        self._sat_slider = QSlider(Qt.Orientation.Horizontal)
        self._sat_slider.setRange(-100, 100)
        self._sat_slider.valueChanged.connect(self._on_adjustments_changed)
        adj_layout.addWidget(self._sat_label)
        adj_layout.addWidget(self._sat_slider)

        self._reset_adj_btn = QPushButton()
        self._reset_adj_btn.clicked.connect(self._reset_adjustments)
        adj_layout.addWidget(self._reset_adj_btn)
        layout.addWidget(adj_card)

        # Card 2: Measure & Calibrate
        self._meas_card_title = QLabel()
        meas_card, meas_layout = self._make_card(self._meas_card_title)

        self._calib_status_label = QLabel()
        self._calib_status_label.setObjectName("FieldLabel")
        meas_layout.addWidget(self._calib_status_label)

        # Calibration presets selector + Save / Delete
        self._calib_preset_label = QLabel()
        self._calib_preset_label.setObjectName("FieldLabel")
        meas_layout.addWidget(self._calib_preset_label)

        preset_row = QHBoxLayout()
        preset_row.setSpacing(4)
        self._calib_preset_combo = QComboBox()
        self._calib_preset_combo.currentIndexChanged.connect(self._on_calib_preset_selected)
        self._calib_preset_save_btn = QPushButton()
        self._calib_preset_save_btn.setFixedWidth(48)
        self._calib_preset_save_btn.clicked.connect(self._save_calib_preset)
        self._calib_preset_del_btn = QPushButton()
        self._calib_preset_del_btn.setFixedWidth(46)
        self._calib_preset_del_btn.clicked.connect(self._delete_calib_preset)
        preset_row.addWidget(self._calib_preset_combo, stretch=1)
        preset_row.addWidget(self._calib_preset_save_btn)
        preset_row.addWidget(self._calib_preset_del_btn)
        meas_layout.addLayout(preset_row)

        self._tool_group = QButtonGroup(self)
        self._tool_group.setExclusive(True)

        calib_row = QHBoxLayout()
        calib_row.setSpacing(6)
        self._calib_btn = QPushButton()
        self._calib_btn.setCheckable(True)
        self._calib_btn.setProperty("segmented", True)
        self._calib_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_CALIBRATE))
        self._measure_btn = QPushButton()
        self._measure_btn.setCheckable(True)
        self._measure_btn.setProperty("segmented", True)
        self._measure_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_MEASURE))
        self._tool_group.addButton(self._calib_btn)
        self._tool_group.addButton(self._measure_btn)
        calib_row.addWidget(self._calib_btn)
        calib_row.addWidget(self._measure_btn)
        meas_layout.addLayout(calib_row)

        self._scale_bar_check = QCheckBox()
        self._scale_bar_check.toggled.connect(self._on_scale_bar_toggled)
        meas_layout.addWidget(self._scale_bar_check)

        scale_style_row = QHBoxLayout()
        scale_style_row.setSpacing(6)
        self._scale_style_label = QLabel()
        self._scale_style_label.setObjectName("FieldLabel")
        self._scale_style_combo = QComboBox()
        self._scale_style_combo.addItem("", "bar")
        self._scale_style_combo.addItem("", "ruler")
        self._scale_style_combo.addItem("", "crosshair")
        self._scale_style_combo.addItem("", "grid")
        self._scale_style_combo.currentIndexChanged.connect(self._on_scale_style_changed)
        scale_style_row.addWidget(self._scale_style_label)
        scale_style_row.addWidget(self._scale_style_combo, stretch=1)
        meas_layout.addLayout(scale_style_row)

        meas_act_row = QHBoxLayout()
        meas_act_row.setSpacing(6)
        self._clear_meas_btn = QPushButton()
        self._clear_meas_btn.clicked.connect(self._preview.clear_measurements)
        self._reset_calib_btn = QPushButton()
        self._reset_calib_btn.clicked.connect(self._reset_calibration)
        meas_act_row.addWidget(self._clear_meas_btn)
        meas_act_row.addWidget(self._reset_calib_btn)
        meas_layout.addLayout(meas_act_row)
        layout.addWidget(meas_card)

        # Card 3: Annotations
        self._ann_card_title = QLabel()
        ann_card, ann_layout = self._make_card(self._ann_card_title)

        tool_row = QHBoxLayout()
        tool_row.setSpacing(4)
        self._pan_btn = QPushButton()
        self._pan_btn.setCheckable(True)
        self._pan_btn.setProperty("segmented", True)
        self._pan_btn.setChecked(True)
        self._pan_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_PAN))

        self._arrow_btn = QPushButton()
        self._arrow_btn.setCheckable(True)
        self._arrow_btn.setProperty("segmented", True)
        self._arrow_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_ARROW))

        self._rect_btn = QPushButton()
        self._rect_btn.setCheckable(True)
        self._rect_btn.setProperty("segmented", True)
        self._rect_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_RECT))

        self._text_btn = QPushButton()
        self._text_btn.setCheckable(True)
        self._text_btn.setProperty("segmented", True)
        self._text_btn.clicked.connect(lambda: self._set_tool_mode(PreviewWidget.MODE_TEXT))

        for btn in (self._pan_btn, self._arrow_btn, self._rect_btn, self._text_btn):
            self._tool_group.addButton(btn)
            tool_row.addWidget(btn)
        ann_layout.addLayout(tool_row)

        # Color swatches
        color_row = QHBoxLayout()
        color_row.setSpacing(6)
        self._color_group = QButtonGroup(self)
        self._color_group.setExclusive(True)
        for i, (hex_col, bgr) in enumerate(ANNOTATION_COLORS):
            swatch = QPushButton()
            swatch.setCheckable(True)
            swatch.setFixedSize(26, 22)
            swatch.setStyleSheet(
                f"QPushButton {{ background-color: {hex_col}; border: 2px solid #334155; border-radius: 4px; }}"
                f"QPushButton:checked {{ border: 2px solid #3b82f6; }}"
            )
            swatch.clicked.connect(lambda _c=False, c=bgr: self._preview.set_annotation_color(c))
            if i == 0:
                swatch.setChecked(True)
            self._color_group.addButton(swatch)
            color_row.addWidget(swatch)
        color_row.addStretch(1)
        ann_layout.addLayout(color_row)

        ann_act_row = QHBoxLayout()
        ann_act_row.setSpacing(6)
        self._undo_ann_btn = QPushButton()
        self._undo_ann_btn.clicked.connect(self._preview.undo_annotation)
        self._clear_ann_btn = QPushButton()
        self._clear_ann_btn.clicked.connect(self._preview.clear_annotations)
        ann_act_row.addWidget(self._undo_ann_btn)
        ann_act_row.addWidget(self._clear_ann_btn)
        ann_layout.addLayout(ann_act_row)

        self._burn_overlays_check = QCheckBox()
        self._burn_overlays_check.toggled.connect(self._on_burn_overlays_toggled)
        ann_layout.addWidget(self._burn_overlays_check)
        layout.addWidget(ann_card)

        # Card 4: Timelapse
        self._tl_card_title = QLabel()
        tl_card, tl_layout = self._make_card(self._tl_card_title)
        self._tl_status_label = QLabel()
        self._tl_status_label.setObjectName("FieldLabel")
        tl_layout.addWidget(self._tl_status_label)

        self._tl_btn = QPushButton()
        self._tl_btn.clicked.connect(self._toggle_timelapse)
        tl_layout.addWidget(self._tl_btn)
        layout.addWidget(tl_card)

        layout.addStretch(1)
        return self._wrap_scroll(inner)

    def _register_shortcuts(self) -> None:
        QShortcut(QKeySequence(Qt.Key.Key_Space), self, activated=self._capture_snapshot)
        QShortcut(QKeySequence("Ctrl+S"), self, activated=self._capture_snapshot)
        QShortcut(
            QKeySequence.StandardKey.Copy,
            self,
            activated=self._on_copy_shortcut,
        )
        QShortcut(QKeySequence("R"), self, activated=self._toggle_recording)
        QShortcut(QKeySequence("Ctrl+R"), self, activated=self._toggle_recording)
        QShortcut(QKeySequence("+"), self, activated=self._preview.zoom_in)
        QShortcut(QKeySequence("="), self, activated=self._preview.zoom_in)
        QShortcut(QKeySequence("Ctrl++"), self, activated=self._preview.zoom_in)
        QShortcut(QKeySequence("-"), self, activated=self._preview.zoom_out)
        QShortcut(QKeySequence("Ctrl+-"), self, activated=self._preview.zoom_out)
        QShortcut(QKeySequence("0"), self, activated=self._preview.reset_zoom)
        QShortcut(QKeySequence("Ctrl+0"), self, activated=self._preview.reset_zoom)
        QShortcut(QKeySequence("F11"), self, activated=self._toggle_preview_fullscreen)
        QShortcut(QKeySequence(Qt.Key.Key_Escape), self, activated=self._handle_escape)

    def _restore_window_geometry(self) -> None:
        geom = self._config.window_geometry
        if isinstance(geom, list) and len(geom) == 4:
            self.setGeometry(int(geom[0]), int(geom[1]), int(geom[2]), int(geom[3]))

    def _sync_ui_from_config(self) -> None:
        self._lang_combo.blockSignals(True)
        l_idx = self._lang_combo.findData(self._config.language)
        if l_idx >= 0:
            self._lang_combo.setCurrentIndex(l_idx)
        self._lang_combo.blockSignals(False)

        self._theme_combo.blockSignals(True)
        t_idx = self._theme_combo.findData(self._config.theme_mode)
        if t_idx >= 0:
            self._theme_combo.setCurrentIndex(t_idx)
        self._theme_combo.blockSignals(False)

        self._fmt_png_btn.setChecked(self._config.image_format == "png")
        self._fmt_jpg_btn.setChecked(self._config.image_format == "jpg")
        self._audio_on_btn.setChecked(self._config.record_audio)
        self._audio_off_btn.setChecked(not self._config.record_audio)

        self._flip_h_check.blockSignals(True)
        self._flip_v_check.blockSignals(True)
        self._flip_h_check.setChecked(self._config.flip_h)
        self._flip_v_check.setChecked(self._config.flip_v)
        self._flip_h_check.blockSignals(False)
        self._flip_v_check.blockSignals(False)

        rot_val = self._config.rotation % 360
        self._rot_slider.blockSignals(True)
        self._rot_slider.setValue(rot_val)
        self._rot_slider.blockSignals(False)
        self._rot_val.setText(f"{rot_val}°")
        self._sync_rotation_buttons(rot_val)

        self._tilt_spin.blockSignals(True)
        self._tilt_spin.setValue(self._config.tilt_correction)
        self._tilt_spin.blockSignals(False)

        # Tool tab controls
        for slider, val in (
            (self._bright_slider, self._config.brightness),
            (self._contrast_slider, self._config.contrast),
            (self._sat_slider, self._config.saturation),
        ):
            slider.blockSignals(True)
            slider.setValue(val)
            slider.blockSignals(False)

        self._scale_bar_check.blockSignals(True)
        self._scale_bar_check.setChecked(self._config.show_scale_bar)
        self._scale_bar_check.blockSignals(False)
        self._quick_scale_bar_check.blockSignals(True)
        self._quick_scale_bar_check.setChecked(self._config.show_scale_bar)
        self._quick_scale_bar_check.blockSignals(False)

        self._scale_style_combo.blockSignals(True)
        st_idx = self._scale_style_combo.findData(self._config.scale_bar_style)
        self._scale_style_combo.setCurrentIndex(max(st_idx, 0))
        self._scale_style_combo.blockSignals(False)

        self._burn_overlays_check.blockSignals(True)
        self._burn_overlays_check.setChecked(self._config.burn_overlays_to_capture)
        self._burn_overlays_check.blockSignals(False)

        self._preview.set_calibration(
            self._config.px_per_mm,
            self._config.calibration_base_width,
            self._config.show_scale_bar,
            self._config.scale_bar_style,
        )
        self._refresh_calib_presets_combo()
        self._gallery_strip.set_save_dir(Path(self._config.save_dir))
        self._update_overlay_badge()

    def _apply_translations(self) -> None:
        self._subtitle_label.setText(self._t("app_subtitle"))
        self._sidebar_tabs.setTabText(0, self._t("tab_basic"))
        self._sidebar_tabs.setTabText(1, self._t("tab_tools"))

        # Basic tab
        self._lang_card_title.setText(self._t("language_card"))
        self._theme_combo.blockSignals(True)
        self._theme_combo.setItemText(0, self._t("theme_system"))
        self._theme_combo.setItemText(1, self._t("theme_dark"))
        self._theme_combo.setItemText(2, self._t("theme_light"))
        self._theme_combo.blockSignals(False)
        self._cam_card_title.setText(self._t("camera_card"))
        self._refresh_btn.setText(f"↻ {self._t('refresh')}")
        self._cap_card_title.setText(self._t("capture_card"))
        self._snap_btn.setText(f"📷  {self._t('snap')}")
        self._update_record_button_text()
        self._audio_off_btn.setText(self._t("audio_off"))
        self._audio_on_btn.setText(self._t("audio_on"))
        self._open_folder_btn.setText(self._t("open_folder"))
        self._choose_folder_btn.setText(self._t("choose_folder"))
        self._copy_btn.setText(f"📋  {self._t('copy_image')}")
        self._fullscreen_btn.setText(
            self._t("exit_fullscreen")
            if self._preview_fullscreen
            else self._t("preview_fullscreen")
        )
        self._zoom_card_title.setText(self._t("zoom_card"))
        self._update_zoom_label()
        self._view_card_title.setText(self._t("view_card"))
        self._flip_h_check.setText(self._t("horizontal_mirror"))
        self._flip_v_check.setText(self._t("vertical_flip"))
        self._quick_scale_bar_check.setText(self._t("show_scale_bar"))
        self._rot_label.setText(self._t("rotation"))
        self._tilt_label.setText(self._t("tilt_correction"))
        self._settings_btn.setText(f"⚙  {self._t('settings')}")

        # Tools tab
        self._adj_card_title.setText(self._t("adjust_card"))
        self._update_adjustment_labels()
        self._reset_adj_btn.setText(self._t("reset_adjust"))
        self._meas_card_title.setText(self._t("measure_card"))
        self._calib_preset_label.setText(self._t("calib_preset_label"))
        self._calib_preset_save_btn.setText(self._t("calib_preset_save"))
        self._calib_preset_del_btn.setText(self._t("calib_preset_delete"))
        self._refresh_calib_presets_combo()
        self._update_calib_label()
        self._calib_btn.setText(self._t("calibrate_btn"))
        self._measure_btn.setText(self._t("measure_btn"))
        self._scale_bar_check.setText(self._t("show_scale_bar"))
        self._scale_style_label.setText(self._t("scale_bar_style"))
        self._scale_style_combo.blockSignals(True)
        self._scale_style_combo.setItemText(0, self._t("scale_style_bar"))
        self._scale_style_combo.setItemText(1, self._t("scale_style_ruler"))
        self._scale_style_combo.setItemText(2, self._t("scale_style_crosshair"))
        self._scale_style_combo.setItemText(3, self._t("scale_style_grid"))
        self._scale_style_combo.blockSignals(False)
        self._clear_meas_btn.setText(self._t("clear_measure"))
        self._reset_calib_btn.setText(self._t("calib_preset_reset"))
        self._ann_card_title.setText(self._t("annotate_card"))
        self._pan_btn.setText(self._t("tool_pan"))
        self._arrow_btn.setText(self._t("tool_arrow"))
        self._rect_btn.setText(self._t("tool_rect"))
        self._text_btn.setText(self._t("tool_text"))
        self._undo_ann_btn.setText(self._t("undo"))
        self._clear_ann_btn.setText(self._t("clear_all"))
        self._burn_overlays_check.setText(self._t("burn_overlays"))
        self._tl_card_title.setText(self._t("timelapse_card"))
        self._update_timelapse_ui()

        self._shortcuts_label.setText(self._t("shortcuts_footer"))
        self._gallery_strip.set_language(self._config.language)
        self._update_overlay_badge()
        if self._is_connected:
            self._set_pill_state("rec" if self._recorder.is_recording else "live")
            self._footer_status.setText(
                self._t(
                    "status_connected",
                    w=self._current_width,
                    h=self._current_height,
                    fps=self._current_fps,
                )
            )
        else:
            self._set_pill_state("wait")

    def _update_adjustment_labels(self) -> None:
        self._bright_label.setText(f"{self._t('brightness')}: {self._config.brightness:+d}")
        self._contrast_label.setText(f"{self._t('contrast')}: {self._config.contrast:+d}")
        self._sat_label.setText(f"{self._t('saturation')}: {self._config.saturation:+d}")

    def _update_calib_label(self) -> None:
        if self._config.px_per_mm > 0.0:
            self._calib_status_label.setText(
                self._t("calib_status_ok", ppm=self._config.px_per_mm)
            )
        else:
            self._calib_status_label.setText(self._t("calib_status_none"))

    def _update_timelapse_ui(self) -> None:
        if self._timelapse.is_active:
            self._tl_btn.setText(f"■  {self._t('timelapse_stop')}")
            self._tl_status_label.setText(
                self._t(
                    "timelapse_running",
                    count=self._timelapse.frame_count,
                    sec=self._config.timelapse_interval_sec,
                )
            )
        else:
            self._tl_btn.setText(f"⏱  {self._t('timelapse_start')}")
            self._tl_status_label.setText(self._t("timelapse_idle"))

    def _set_pill_state(self, state: str) -> None:
        self._status_pill.setProperty("state", state)
        self._status_pill.style().unpolish(self._status_pill)
        self._status_pill.style().polish(self._status_pill)
        key = {"live": "badge_live", "rec": "badge_rec"}.get(state, "badge_wait")
        self._status_pill.setText(self._t(key))

    def _update_record_button_text(self) -> None:
        recording = self._recorder.is_recording
        self._record_btn.setProperty("recording", recording)
        self._record_btn.style().unpolish(self._record_btn)
        self._record_btn.style().polish(self._record_btn)
        label = self._t("record_stop") if recording else self._t("record_start")
        icon = "■" if recording else "●"
        self._record_btn.setText(f"{icon}  {label}")

    def _update_zoom_label(self) -> None:
        pct = round(self._preview.zoom * 100)
        if pct == 100:
            self._zoom_reset_btn.setText(self._t("original_zoom"))
        else:
            self._zoom_reset_btn.setText(f"{self._t('original_zoom')}  [{pct}%]")

    def _update_overlay_badge(self) -> None:
        parts: list[str] = []
        if self._config.flip_h:
            parts.append(self._t("mirror_badge_h"))
        if self._config.flip_v:
            parts.append(self._t("mirror_badge_v"))
        rot = self._config.rotation % 360
        tilt = round(self._config.tilt_correction, 1)
        has_rot = rot != 0
        has_tilt = abs(tilt) >= 0.05
        if has_rot and has_tilt:
            parts.append(f"{rot}° ({self._t('tilt_badge', angle=tilt)})")
        elif has_rot:
            parts.append(f"{rot}°")
        elif has_tilt:
            parts.append(self._t("tilt_badge", angle=tilt))
        if self._preview.zoom > 1.0:
            parts.append(f"{round(self._preview.zoom * 100)}%")
        self._preview.set_overlay_badge("  |  ".join(parts))

    # ------------------------------------------------------------------
    # Camera Discovery & Lifecycle
    # ------------------------------------------------------------------
    def refresh_cameras(self) -> None:
        self._stop_capture()
        self._cameras = list_cameras()

        self._camera_combo.blockSignals(True)
        self._camera_combo.clear()
        for cam in self._cameras:
            self._camera_combo.addItem(cam.name, cam.index)
        self._camera_combo.blockSignals(False)

        if not self._cameras:
            self._resolution_combo.blockSignals(True)
            self._resolution_combo.clear()
            self._resolution_combo.blockSignals(False)
            self._is_connected = False
            self._set_pill_state("wait")
            self._preview.clear_frame(self._t("status_no_camera"))
            self._footer_status.setText(self._t("status_no_camera_bar"))
            return

        target_idx = 0
        if self._config.camera_name:
            for i, cam in enumerate(self._cameras):
                if cam.name == self._config.camera_name:
                    target_idx = i
                    break
        else:
            for i, cam in enumerate(self._cameras):
                if "microscope" in cam.name.lower():
                    target_idx = i
                    break

        self._camera_combo.blockSignals(True)
        self._camera_combo.setCurrentIndex(target_idx)
        self._camera_combo.blockSignals(False)
        self._populate_resolutions(self._cameras[target_idx])
        self._start_selected_camera()

    def _populate_resolutions(self, camera: CameraInfo) -> None:
        self._resolution_combo.blockSignals(True)
        self._resolution_combo.clear()
        for w, h, fps in camera.resolutions:
            self._resolution_combo.addItem(f"{w} × {h} @ {fps}fps", (w, h, fps))

        saved_w, saved_h = self._config.resolution
        selected = 0
        for i, (w, h, _fps) in enumerate(camera.resolutions):
            if w == saved_w and h == saved_h:
                selected = i
                break
        self._resolution_combo.setCurrentIndex(selected)
        self._resolution_combo.blockSignals(False)

    def _on_camera_selected(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._cameras):
            return
        cam = self._cameras[idx]
        self._config.camera_name = cam.name
        self._populate_resolutions(cam)
        self._start_selected_camera()

    def _on_resolution_selected(self, idx: int) -> None:
        if idx < 0:
            return
        data = self._resolution_combo.currentData()
        if data:
            w, h, _fps = data
            self._config.resolution = [w, h]
            self._start_selected_camera()

    def _start_selected_camera(self) -> None:
        if self._recorder.is_recording:
            self._stop_recording()
        if self._timelapse.is_active:
            self._stop_timelapse()
        self._stop_capture()

        cam_idx = self._camera_combo.currentIndex()
        if cam_idx < 0 or cam_idx >= len(self._cameras):
            return

        cam = self._cameras[cam_idx]
        self._config.camera_name = cam.name
        res_data = self._resolution_combo.currentData()
        w, h, fps = res_data if res_data else (1280, 720, 30)
        self._config.resolution = [w, h]

        self._is_connected = False
        self._set_pill_state("wait")
        connecting_msg = self._t("status_connecting", name=cam.name)
        self._preview.clear_frame(connecting_msg)
        self._footer_status.setText(connecting_msg)

        thread = CameraCaptureThread(
            camera_index=cam.index,
            width=w,
            height=h,
            target_fps=fps,
            parent=self,
        )
        thread.frame_ready.connect(self._on_frame_ready)
        thread.camera_connected.connect(self._on_camera_connected)
        thread.camera_disconnected.connect(self._on_camera_disconnected)
        thread.status_changed.connect(self._footer_status.setText)
        self._capture_thread = thread
        thread.start()

    def _stop_capture(self) -> None:
        if self._capture_thread is not None:
            self._capture_thread.stop()
            self._capture_thread = None
        self._latest_processed_frame = None
        self._is_connected = False

    def _on_camera_connected(self, width: int, height: int, fps: float) -> None:
        self._is_connected = True
        self._current_width = width
        self._current_height = height
        self._current_fps = fps
        self._set_pill_state("rec" if self._recorder.is_recording else "live")
        self._footer_status.setText(self._t("status_connected", w=width, h=height, fps=fps))

    def _on_camera_disconnected(self, _message: str) -> None:
        if self._recorder.is_recording:
            self._stop_recording(show_notice=False)
            QMessageBox.warning(
                self,
                self._t("warn_disconnect_title"),
                self._t("warn_disconnect_body"),
            )
        if self._timelapse.is_active:
            self._stop_timelapse()
        self._is_connected = False
        self._latest_processed_frame = None
        self._set_pill_state("wait")
        msg = self._t("status_disconnected")
        self._preview.clear_frame(msg)
        self._footer_status.setText(msg)

    def _on_frame_ready(self, raw_frame: np.ndarray) -> None:
        processed = apply_orientation(
            raw_frame,
            rotation=self._config.rotation,
            flip_h=self._config.flip_h,
            flip_v=self._config.flip_v,
            tilt_correction=self._config.tilt_correction,
        )
        processed = apply_image_adjustments(
            processed,
            brightness=self._config.brightness,
            contrast=self._config.contrast,
            saturation=self._config.saturation,
        )
        self._latest_processed_frame = processed
        self._preview.set_frame(processed)

        if self._recorder.is_recording:
            rec_frame = self._prepare_capture_frame(processed)
            self._recorder.write_frame(rec_frame)

    # ------------------------------------------------------------------
    # Control Handlers
    # ------------------------------------------------------------------
    def _on_language_changed(self, _idx: int) -> None:
        lang = str(self._lang_combo.currentData())
        if lang in ("ja", "en") and lang != self._config.language:
            self._config.language = lang
            self._apply_translations()
            self._config.save()

    def _on_theme_changed(self, _idx: int) -> None:
        mode = str(self._theme_combo.currentData())
        if mode in ("system", "dark", "light") and mode != self._config.theme_mode:
            self._config.theme_mode = mode
            self._apply_current_theme()
            self._config.save()

    def _on_system_color_scheme_changed(self, _scheme) -> None:
        if self._config.theme_mode == "system":
            self._apply_current_theme()

    def _apply_current_theme(self) -> None:
        qapp = QApplication.instance()
        apply_theme(qapp if isinstance(qapp, QApplication) else None, self._config.theme_mode)

    def _on_zoom_slider_changed(self, value: int) -> None:
        self._preview.set_zoom(value / 100.0)

    def _on_zoom_changed(self, zoom: float) -> None:
        slider_val = round(zoom * 100)
        if self._zoom_slider.value() != slider_val:
            self._zoom_slider.blockSignals(True)
            self._zoom_slider.setValue(slider_val)
            self._zoom_slider.blockSignals(False)
        self._update_zoom_label()
        self._update_overlay_badge()
        if self._latest_processed_frame is not None:
            self._preview.set_frame(self._latest_processed_frame)

    def _sync_rotation_buttons(self, angle: int) -> None:
        normalized = angle % 360
        for deg, btn in self._rot_buttons.items():
            btn.blockSignals(True)
            btn.setChecked(normalized == deg)
            btn.blockSignals(False)

    def _set_rotation(self, degrees: int) -> None:
        deg = degrees % 360
        self._config.rotation = deg
        self._rot_slider.blockSignals(True)
        self._rot_slider.setValue(deg)
        self._rot_slider.blockSignals(False)
        self._rot_val.setText(f"{deg}°")
        self._sync_rotation_buttons(deg)
        self._update_overlay_badge()

    def _on_rotation_slider_changed(self, value: int) -> None:
        self._config.rotation = value % 360
        self._rot_val.setText(f"{value}°")
        self._sync_rotation_buttons(value)
        self._update_overlay_badge()

    def _step_tilt_correction(self, delta: float) -> None:
        next_val = round(self._tilt_spin.value() + delta, 1)
        self._tilt_spin.setValue(max(-45.0, min(45.0, next_val)))

    def _on_tilt_correction_changed(self, value: float) -> None:
        rounded = round(float(value), 1)
        self._config.tilt_correction = 0.0 if rounded == 0.0 else rounded
        self._update_overlay_badge()

    def _on_flip_h_toggled(self, checked: bool) -> None:
        self._config.flip_h = checked
        self._update_overlay_badge()

    def _on_flip_v_toggled(self, checked: bool) -> None:
        self._config.flip_v = checked
        self._update_overlay_badge()

    def _set_image_format(self, fmt: str) -> None:
        if fmt in ("png", "jpg"):
            self._config.image_format = fmt

    def _set_record_audio(self, enabled: bool) -> None:
        self._config.record_audio = enabled

    def _on_adjustments_changed(self) -> None:
        self._config.brightness = self._bright_slider.value()
        self._config.contrast = self._contrast_slider.value()
        self._config.saturation = self._sat_slider.value()
        self._update_adjustment_labels()

    def _reset_adjustments(self) -> None:
        self._bright_slider.setValue(0)
        self._contrast_slider.setValue(0)
        self._sat_slider.setValue(0)

    def _set_tool_mode(self, mode: str) -> None:
        self._preview.set_mode(mode)
        hints = {
            PreviewWidget.MODE_CALIBRATE: "mode_hint_calibrate",
            PreviewWidget.MODE_MEASURE: "mode_hint_measure",
            PreviewWidget.MODE_ARROW: "mode_hint_arrow",
            PreviewWidget.MODE_RECT: "mode_hint_rect",
            PreviewWidget.MODE_TEXT: "mode_hint_text",
        }
        if mode in hints:
            self._footer_status.setText(self._t(hints[mode]))

    def _refresh_calib_presets_combo(self) -> None:
        self._calib_preset_combo.blockSignals(True)
        self._calib_preset_combo.clear()
        self._calib_preset_combo.addItem(self._t("calib_preset_custom"), "")
        for name, entry in self._config.calibration_presets.items():
            ppm = float(entry["px_per_mm"])
            self._calib_preset_combo.addItem(f"{name} ({ppm:.1f} px/mm)", name)
        idx = self._calib_preset_combo.findData(self._config.active_calibration_preset)
        self._calib_preset_combo.setCurrentIndex(max(idx, 0))
        self._calib_preset_combo.blockSignals(False)
        self._calib_preset_del_btn.setEnabled(bool(self._config.active_calibration_preset))

    def _on_calib_preset_selected(self, _idx: int) -> None:
        name = str(self._calib_preset_combo.currentData() or "")
        self._config.active_calibration_preset = name
        self._calib_preset_del_btn.setEnabled(bool(name))
        if name and name in self._config.calibration_presets:
            entry = self._config.calibration_presets[name]
            self._config.px_per_mm = float(entry["px_per_mm"])
            self._config.calibration_base_width = int(entry["base_width"])
            self._config.show_scale_bar = True
            self._scale_bar_check.blockSignals(True)
            self._scale_bar_check.setChecked(True)
            self._scale_bar_check.blockSignals(False)
            self._preview.set_calibration(
                self._config.px_per_mm,
                self._config.calibration_base_width,
                self._config.show_scale_bar,
                self._config.scale_bar_style,
            )
            self._update_calib_label()
            self._config.save()
            self._footer_status.setText(
                self._t("status_preset_loaded", name=name, ppm=self._config.px_per_mm)
            )

    def _save_calib_preset(self) -> None:
        if self._config.px_per_mm <= 0.0:
            self._footer_status.setText(self._t("status_calib_need_first"))
            return

        default_name = self._config.active_calibration_preset
        if not default_name:
            min_name = self._t("dlg_preset_default_min")
            max_name = self._t("dlg_preset_default_max")
            default_name = min_name if min_name not in self._config.calibration_presets else max_name

        name, ok = QInputDialog.getText(
            self,
            self._t("dlg_preset_title"),
            self._t("dlg_preset_prompt"),
            text=default_name,
        )
        name = name.strip()
        if not ok or not name:
            return

        self._config.calibration_presets[name] = {
            "px_per_mm": self._config.px_per_mm,
            "base_width": self._config.calibration_base_width,
        }
        self._config.active_calibration_preset = name
        self._refresh_calib_presets_combo()
        self._config.save()
        self._footer_status.setText(self._t("status_preset_saved", name=name))

    def _delete_calib_preset(self) -> None:
        name = self._config.active_calibration_preset
        if not name or name not in self._config.calibration_presets:
            return
        del self._config.calibration_presets[name]
        self._config.active_calibration_preset = ""
        self._refresh_calib_presets_combo()
        self._config.save()
        self._footer_status.setText(self._t("status_preset_deleted", name=name))

    def _reset_calibration(self) -> None:
        self._config.px_per_mm = 0.0
        self._config.active_calibration_preset = ""
        self._config.show_scale_bar = False
        self._scale_bar_check.blockSignals(True)
        self._scale_bar_check.setChecked(False)
        self._scale_bar_check.blockSignals(False)
        self._preview.set_calibration(0.0, self._config.calibration_base_width, False)
        self._refresh_calib_presets_combo()
        self._update_calib_label()
        self._config.save()
        self._footer_status.setText(self._t("status_calib_reset"))

    def _on_calibration_measured(self, px_dist: float) -> None:
        real_mm, ok = QInputDialog.getDouble(
            self,
            self._t("dlg_calib_title"),
            self._t("dlg_calib_prompt", px=px_dist),
            1.0,
            0.001,
            10000.0,
            3,
        )
        if ok and real_mm > 0:
            ppm = px_dist / real_mm
            self._config.px_per_mm = ppm
            self._config.calibration_base_width = max(160, self._current_width or 1280)
            self._config.show_scale_bar = True
            self._scale_bar_check.setChecked(True)
            if (
                self._config.active_calibration_preset
                and self._config.active_calibration_preset in self._config.calibration_presets
            ):
                self._config.calibration_presets[self._config.active_calibration_preset] = {
                    "px_per_mm": ppm,
                    "base_width": self._config.calibration_base_width,
                }
            self._preview.set_calibration(
                self._config.px_per_mm,
                self._config.calibration_base_width,
                self._config.show_scale_bar,
                self._config.scale_bar_style,
            )
            self._refresh_calib_presets_combo()
            self._update_calib_label()
            self._config.save()
            self._footer_status.setText(self._t("dlg_calib_done", ppm=ppm))
        self._pan_btn.setChecked(True)
        self._set_tool_mode(PreviewWidget.MODE_PAN)

    def _on_text_requested(self, nx: float, ny: float) -> None:
        text, ok = QInputDialog.getText(
            self, self._t("dlg_text_title"), self._t("dlg_text_prompt")
        )
        if ok and text.strip():
            self._preview.add_text_annotation(nx, ny, text)

    def _on_scale_bar_toggled(self, checked: bool) -> None:
        self._config.show_scale_bar = checked
        for cb in (self._scale_bar_check, self._quick_scale_bar_check):
            if cb.isChecked() != checked:
                cb.blockSignals(True)
                cb.setChecked(checked)
                cb.blockSignals(False)
        self._preview.set_calibration(
            self._config.px_per_mm,
            self._config.calibration_base_width,
            checked,
            self._config.scale_bar_style,
        )

    def _on_scale_style_changed(self, _idx: int) -> None:
        style = str(self._scale_style_combo.currentData() or "bar")
        if style in ("bar", "ruler", "crosshair", "grid"):
            self._config.scale_bar_style = style
            self._preview.set_calibration(
                self._config.px_per_mm,
                self._config.calibration_base_width,
                self._config.show_scale_bar,
                style,
            )
            self._config.save()

    @staticmethod
    def _resolve_icon_png() -> Path:
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            bundled = Path(meipass) / "scopelite" / "assets" / "scopelite.png"
            if bundled.exists():
                return bundled
        return Path(__file__).resolve().parents[1] / "assets" / "scopelite.png"

    def _on_burn_overlays_toggled(self, checked: bool) -> None:
        self._config.burn_overlays_to_capture = checked

    def _handle_escape(self) -> None:
        if self._preview_fullscreen:
            self._exit_preview_fullscreen()
        elif self._preview.mode != PreviewWidget.MODE_PAN:
            self._pan_btn.setChecked(True)
            self._set_tool_mode(PreviewWidget.MODE_PAN)

    def _toggle_preview_fullscreen(self) -> None:
        if self._preview_fullscreen:
            self._exit_preview_fullscreen()
        else:
            self._preview_fullscreen = True
            self._header_bar.hide()
            self._sidebar_tabs.hide()
            self._gallery_strip.hide()
            self._footer_bar.hide()
            self.showFullScreen()

    def _exit_preview_fullscreen(self) -> None:
        if not self._preview_fullscreen:
            return
        self._preview_fullscreen = False
        self.showNormal()
        self._header_bar.show()
        self._sidebar_tabs.show()
        self._gallery_strip.show()
        self._footer_bar.show()
        self._fullscreen_btn.setText(self._t("preview_fullscreen"))

    def _prepare_capture_frame(self, processed_frame: np.ndarray) -> np.ndarray:
        frame = processed_frame
        zoom_applied = 1.0
        if self._config.apply_zoom_to_capture and self._preview.zoom > 1.0:
            pan_x, pan_y = self._preview.pan
            frame = apply_digital_zoom(frame, self._preview.zoom, pan_x, pan_y)
            zoom_applied = self._preview.zoom

        if self._config.burn_overlays_to_capture:
            frame = render_overlays_on_frame(
                frame,
                measurements=self._preview.measurements,
                annotations=self._preview.annotations,
                px_per_mm=self._config.px_per_mm,
                base_width=self._config.calibration_base_width,
                show_scale_bar=self._config.show_scale_bar,
                zoom=zoom_applied,
                scale_bar_style=self._config.scale_bar_style,
            )
        return frame

    # ------------------------------------------------------------------
    # Snapshot, Video Recording & Timelapse
    # ------------------------------------------------------------------
    def _on_copy_shortcut(self) -> None:
        focus = QApplication.focusWidget()
        if isinstance(focus, QLineEdit) and focus.hasSelectedText():
            focus.copy()
            return
        if isinstance(focus, QAbstractSpinBox):
            le = focus.lineEdit()
            if le is not None and le.hasSelectedText():
                le.copy()
                return
        self._copy_live_frame_to_clipboard()

    def _copy_live_frame_to_clipboard(self) -> None:
        if self._latest_processed_frame is None:
            self._footer_status.setText(self._t("status_no_frame_copy"))
            return

        frame = self._prepare_capture_frame(self._latest_processed_frame)
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        h, w, ch = rgb.shape
        qimg = QImage(rgb.data, w, h, ch * w, QImage.Format.Format_RGB888).copy()
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setImage(qimg)
            self._preview.show_toast(self._t("toast_copied"))
            self._footer_status.setText(self._t("status_copied"))

    def _copy_gallery_image_to_clipboard(self, path: Path) -> None:
        img = QImage()
        try:
            img.loadFromData(path.read_bytes())
        except OSError:
            return
        if img.isNull():
            return
        clipboard = QApplication.clipboard()
        if clipboard is not None:
            clipboard.setImage(img)
            self._preview.show_toast(self._t("toast_copied"))
            self._footer_status.setText(self._t("status_copied"))

    def _capture_snapshot(self) -> None:
        if self._latest_processed_frame is None:
            self._footer_status.setText(self._t("status_no_frame_snap"))
            return

        frame = self._prepare_capture_frame(self._latest_processed_frame)
        try:
            saved_path = save_snapshot(
                frame=frame,
                save_dir=Path(self._config.save_dir),
                image_format=self._config.image_format,
                jpg_quality=self._config.jpg_quality,
            )
            self._preview.trigger_shutter_flash()
            self._preview.show_toast(self._t("toast_snap_saved", name=saved_path.name))
            if self._config.shutter_sound:
                play_shutter_sound()
            self._gallery_strip.refresh()
            self._footer_status.setText(self._t("status_snap_saved", name=saved_path.name))
        except (OSError, RuntimeError) as exc:
            QMessageBox.critical(
                self,
                self._t("err_save_title"),
                self._t("err_save_body", err=exc),
            )

    def _resolve_audio_device(self) -> AudioDeviceInfo | None:
        devices = list_audio_inputs()
        if not devices:
            return None
        if self._config.audio_device_name:
            for dev in devices:
                if dev.name == self._config.audio_device_name:
                    return dev
        for dev in devices:
            if "microscope" in dev.name.lower():
                return dev
        return devices[0]

    def _toggle_recording(self) -> None:
        if self._recorder.is_recording:
            self._stop_recording()
        else:
            self._start_recording()

    def _start_recording(self) -> None:
        if self._latest_processed_frame is None:
            self._footer_status.setText(self._t("status_no_frame_rec"))
            return

        frame = self._prepare_capture_frame(self._latest_processed_frame)
        h, w = frame.shape[:2]

        audio_idx: int | None = None
        audio_sr = 44100
        audio_ch = 1
        record_audio = self._config.record_audio
        if record_audio:
            audio_dev = self._resolve_audio_device()
            if audio_dev is not None:
                audio_idx = audio_dev.index
                audio_sr = audio_dev.samplerate
                audio_ch = min(2, audio_dev.channels)
            else:
                record_audio = False
                self._footer_status.setText(self._t("status_no_mic"))

        try:
            self._recorder.start(
                save_dir=Path(self._config.save_dir),
                width=w,
                height=h,
                fps=self._current_fps,
                record_audio=record_audio,
                audio_device_index=audio_idx,
                audio_samplerate=audio_sr,
                audio_channels=audio_ch,
            )
        except (OSError, RuntimeError) as exc:
            QMessageBox.critical(
                self,
                self._t("err_rec_title"),
                self._t("err_rec_body", err=exc),
            )
            return

        self._update_record_button_text()
        self._set_pill_state("rec")
        self._rec_timer.start()
        self._update_recording_indicator()
        self._footer_status.setText(self._t("status_rec_started"))

    def _stop_recording(self, show_notice: bool = True) -> None:
        self._rec_timer.stop()
        if not self._timelapse.is_active:
            self._preview.set_recording_badge("")

        result = self._recorder.stop()
        self._update_record_button_text()
        self._set_pill_state("live" if self._is_connected else "wait")

        if result is None:
            return

        if result.warning and show_notice:
            QMessageBox.warning(self, self._t("warn_rec_title"), result.warning)

        suffix = self._t("status_rec_audio_suffix") if result.audio_muxed else ""
        self._preview.show_toast(self._t("toast_rec_saved", name=result.output_path.name))
        self._gallery_strip.refresh()
        self._footer_status.setText(
            self._t(
                "status_rec_saved",
                suffix=suffix,
                name=result.output_path.name,
                sec=result.duration_sec,
            )
        )

    def _update_recording_indicator(self) -> None:
        secs = int(self._recorder.elapsed_seconds)
        mm, ss = divmod(secs, 60)
        self._preview.set_recording_badge(f"● REC {mm:02d}:{ss:02d}")

    def _toggle_timelapse(self) -> None:
        if self._timelapse.is_active:
            self._stop_timelapse()
            return

        if self._latest_processed_frame is None:
            self._footer_status.setText(self._t("status_no_frame_snap"))
            return

        dlg = TimelapseDialog(self._config, parent=self)
        if not dlg.exec():
            return
        dlg.apply_to_config(self._config)
        self._config.save()

        self._timelapse.start(
            save_dir=Path(self._config.save_dir),
            image_format=self._config.image_format,
            jpg_quality=self._config.jpg_quality,
            max_frames=self._config.timelapse_max_frames,
            make_video=self._config.timelapse_make_video,
        )
        self._on_timelapse_tick()
        if self._timelapse.is_active:
            self._tl_timer.start(round(self._config.timelapse_interval_sec * 1000))
            self._update_timelapse_ui()

    def _on_timelapse_tick(self) -> None:
        if not self._timelapse.is_active or self._latest_processed_frame is None:
            return
        frame = self._prepare_capture_frame(self._latest_processed_frame)
        _path, reached_limit = self._timelapse.capture_frame(frame)
        max_str = f"/{self._timelapse.max_frames}" if self._timelapse.max_frames > 0 else ""
        if not self._recorder.is_recording:
            self._preview.set_recording_badge(f"⏱ TL {self._timelapse.frame_count}{max_str}")
        self._update_timelapse_ui()
        if reached_limit:
            self._stop_timelapse()

    def _stop_timelapse(self) -> None:
        self._tl_timer.stop()
        result = self._timelapse.stop()
        if not self._recorder.is_recording:
            self._preview.set_recording_badge("")
        self._update_timelapse_ui()
        if result is not None:
            self._footer_status.setText(
                self._t(
                    "timelapse_done",
                    count=result.frame_count,
                    folder=result.output_dir.name,
                )
            )

    # ------------------------------------------------------------------
    # Save Directory & Settings
    # ------------------------------------------------------------------
    def _choose_save_dir(self) -> None:
        chosen = QFileDialog.getExistingDirectory(
            self, self._t("dlg_choose_dir"), self._config.save_dir
        )
        if chosen:
            self._config.save_dir = chosen
            self._gallery_strip.set_save_dir(Path(chosen))
            self._footer_status.setText(self._t("status_dir_changed", path=chosen))

    def _on_gallery_expanded_changed(self, expanded: bool) -> None:
        self._config.gallery_expanded = expanded

    def _on_gallery_item_opened(self, path: Path) -> None:
        if not path.exists():
            self._gallery_strip.refresh()
            return
        if path.suffix.lower() in VIDEO_EXTS:
            os.startfile(str(path))
            return
        images = self._gallery_strip.image_paths
        if path not in images:
            images = [path]
        dlg = ImageViewerDialog(
            image_paths=images,
            current_path=path,
            lang=self._config.language,
            parent=self,
        )
        dlg.reveal_requested.connect(self._reveal_in_explorer)
        dlg.file_deleted.connect(lambda _p: self._gallery_strip.refresh())
        dlg.exec()

    @staticmethod
    def _reveal_in_explorer(path: Path) -> None:
        if path.exists():
            subprocess.Popen(["explorer", "/select,", str(path)])

    def _delete_gallery_file(self, path: Path) -> None:
        if not path.exists():
            self._gallery_strip.refresh()
            return
        reply = QMessageBox.question(
            self,
            self._t("gallery_delete_title"),
            self._t("gallery_delete_confirm", name=path.name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if reply == QMessageBox.StandardButton.Yes:
            try:
                path.unlink(missing_ok=True)
            except OSError:
                pass
            self._gallery_strip.refresh()

    def _open_save_dir(self) -> None:
        path = Path(self._config.save_dir)
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(str(path))

    def _open_settings(self) -> None:
        dlg = SettingsDialog(self._config, parent=self)
        if dlg.exec():
            dlg.apply_to_config(self._config)
            self._sync_ui_from_config()
            self._apply_translations()
            self._apply_current_theme()
            self._config.save()

    # ------------------------------------------------------------------
    # Shutdown
    # ------------------------------------------------------------------
    def closeEvent(self, event: QCloseEvent) -> None:
        if self._timelapse.is_active:
            self._stop_timelapse()
        if self._recorder.is_recording:
            self._stop_recording(show_notice=False)
        self._stop_capture()

        if not self._preview_fullscreen:
            geom = self.geometry()
            self._config.window_geometry = [geom.x(), geom.y(), geom.width(), geom.height()]
        try:
            self._config.save()
        except OSError:
            pass

        event.accept()
