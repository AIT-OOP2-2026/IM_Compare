

from pathlib import Path
from typing import Iterable, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QApplication,
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

# 仕様の再生速度5段階
PLAYBACK_SPEEDS = ("0.25x", "0.5x", "1.0x", "1.5x", "2.0x")


class IMCompareMainWindow(QMainWindow):
    """IM_Compare のメインウィンドウ（1画面完結 + 重ね先 / サイドレイヤー構成）。"""

    # --- 他担当モジュール接続用シグナル (main.py 等で connect して利用) ---
    # uploader 担当向け
    upload_requested = Signal(str)             # 選択されたファイルパス
    download_requested = Signal(str)           # 保存先ファイルパス

    # domain / 再生処理担当向け
    sync_play_toggled = Signal(bool)           # True: 同時再生 / False: 同時停止
    sync_mute_toggled = Signal(bool)           # True: 同時ミュート
    restart_requested = Signal()               # 最初から再生
    playback_speed_changed = Signal(float)     # 再生速度 (例: 1.0)
    media_play_toggled = Signal(int, bool)     # (media_index: 1 or 2, is_playing)
    media_mute_toggled = Signal(int, bool)     # (media_index: 1 or 2, is_muted)
    overlay_offset_changed = Signal(int, int)  # (x_offset, y_offset)
    overlay_opacity_changed = Signal(int)      # 透過度 0〜100
    parameter_changed = Signal(str, int)       # (param_name, value)

    # state / 履歴担当向け
    history_requested = Signal()               # 履歴一覧の最新データ取得要求
    history_selected = Signal(str)             # 選択された履歴テキスト

    def __init__(self, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("IM_Compare")
        self.resize(1280, 760)
        self.setMinimumSize(960, 620)

        self._sidebar_expanded = True
        self._load_stylesheet()
        self._build_ui()

    def _load_stylesheet(self) -> None:
        """同じフォルダ(src/UI/)の style.qss を読み込んで適用する。"""
        qss_path = Path(__file__).resolve().parent / "style.qss"
        if qss_path.exists():
            self.setStyleSheet(qss_path.read_text(encoding="utf-8"))

    def _build_ui(self) -> None:
        root = QWidget(self)
        root.setObjectName("rootContainer")
        self.setCentralWidget(root)

        root_layout = QVBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        # 上段: 左サイドバー + メイン画面(スタック) + 右側開閉レイヤー
        body_layout = QHBoxLayout()
        body_layout.setContentsMargins(0, 0, 0, 0)
        body_layout.setSpacing(0)

        self.sidebar = self._create_sidebar()
        self.page_stack = QStackedWidget()
        self.compare_page = self._create_compare_page()
        self.overlay_page = self._create_overlay_page()
        self.page_stack.addWidget(self.compare_page)   # index 0: メイン比較画面
        self.page_stack.addWidget(self.overlay_page)   # index 1: 重ね先画面

        self.side_layer_panel = self._create_side_layer_panel()
        self.side_layer_panel.setVisible(False)

        body_layout.addWidget(self.sidebar)
        body_layout.addWidget(self.page_stack, stretch=1)
        body_layout.addWidget(self.side_layer_panel)

        # 下段: 同時操作コントロールバー
        self.bottom_bar = self._create_bottom_control_bar()

        root_layout.addLayout(body_layout, stretch=1)
        root_layout.addWidget(self.bottom_bar)

    # ------------------------------------------------------------------
    # 左サイドバー (1枚目スライド 左枠)
    # ------------------------------------------------------------------
    def _create_sidebar(self) -> QFrame:
        sidebar = QFrame()
        sidebar.setObjectName("sidebar")
        sidebar.setFixedWidth(180)

        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(12, 16, 12, 16)
        layout.setSpacing(10)

        # ハンバーガーメニュー (≡)
        menu_header = QHBoxLayout()
        menu_header.addStretch()
        self.hamburger_btn = QPushButton("≡")
        self.hamburger_btn.setObjectName("hamburgerBtn")
        self.hamburger_btn.setToolTip("メニューを開閉")
        self.hamburger_btn.clicked.connect(self._toggle_sidebar)
        menu_header.addWidget(self.hamburger_btn)
        layout.addLayout(menu_header)

        layout.addStretch(1)

        # 画像のアップロード (ダイアログでは画像・動画とも選択可能)
        self.upload_btn = QPushButton("画像のアップロード")
        self.upload_btn.setProperty("role", "sidebar-btn")
        self.upload_btn.setToolTip("画像または動画ファイルをアップロード")
        self.upload_btn.clicked.connect(self._on_upload_clicked)

        # 履歴の表示 (右側レイヤーを開閉)
        self.history_btn = QPushButton("履歴の表示")
        self.history_btn.setProperty("role", "sidebar-btn")
        self.history_btn.setCheckable(True)
        self.history_btn.clicked.connect(lambda: self._toggle_layer_panel("history"))

        # パラメータ調整 (仕様: パラメータ調節)
        self.param_btn = QPushButton("パラメータ調整")
        self.param_btn.setProperty("role", "sidebar-btn")
        self.param_btn.setCheckable(True)
        self.param_btn.clicked.connect(lambda: self._toggle_layer_panel("param"))

        # ダウンロード (仕様: ダウンロード)
        self.download_btn = QPushButton("ダウンロード")
        self.download_btn.setProperty("role", "sidebar-btn")
        self.download_btn.clicked.connect(self._on_download_clicked)

        self._sidebar_text_buttons = [
            self.upload_btn,
            self.history_btn,
            self.param_btn,
            self.download_btn,
        ]
        for btn in self._sidebar_text_buttons:
            layout.addWidget(btn)

        layout.addStretch(2)
        return sidebar

    # ------------------------------------------------------------------
    # メイン比較画面 (1枚目スライド)
    # ------------------------------------------------------------------
    def _create_compare_page(self) -> QWidget:
        page = QWidget()
        outer = QHBoxLayout(page)
        outer.setContentsMargins(16, 16, 20, 12)
        outer.setSpacing(20)

        # 中央: 上下2段の画像・動画表示エリア
        media_col = QVBoxLayout()
        media_col.setSpacing(8)

        self.media_card_1, self.media_display_1, self.mute_btn_1, self.play_btn_1 = (
            self._create_media_card(1)
        )
        self.media_card_2, self.media_display_2, self.mute_btn_2, self.play_btn_2 = (
            self._create_media_card(2)
        )

        media_col.addWidget(self.media_card_1, stretch=1)
        media_col.addWidget(self.media_card_2, stretch=1)

        # 右列: 右上の「重ねて表示」ボタン
        right_col = QVBoxLayout()
        right_col.setContentsMargins(0, 12, 0, 0)

        self.overlay_open_btn = QPushButton("重ねて表示")
        self.overlay_open_btn.setObjectName("overlayOpenBtn")
        self.overlay_open_btn.setFixedWidth(136)
        self.overlay_open_btn.clicked.connect(lambda: self.page_stack.setCurrentIndex(1))

        right_col.addWidget(self.overlay_open_btn)
        right_col.addStretch(1)

        outer.addLayout(media_col, stretch=1)
        outer.addLayout(right_col)
        return page

    def _create_media_card(self, index: int):
        card = QFrame()
        card.setObjectName(f"mediaCard{index}")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(12, 12, 16, 10)
        card_layout.setSpacing(4)

        display = QLabel(f"画像・動画 {index}（未選択）")
        display.setObjectName(f"mediaDisplay{index}")
        display.setAlignment(Qt.AlignmentFlag.AlignCenter)
        display.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        # パネル右下: 「{index}のみミュート」「{index}のみ再生」
        action_row = QHBoxLayout()
        action_row.addStretch(1)

        action_col = QVBoxLayout()
        action_col.setSpacing(4)

        mute_btn = QPushButton(f"{index}のみミュート")
        mute_btn.setProperty("role", "panel-action-btn")
        mute_btn.setCheckable(True)
        mute_btn.toggled.connect(lambda checked, i=index: self.media_mute_toggled.emit(i, checked))

        play_btn = QPushButton(f"{index}のみ再生")
        play_btn.setProperty("role", "panel-action-btn")
        play_btn.setCheckable(True)
        play_btn.toggled.connect(
            lambda checked, i=index, b=play_btn: self._on_individual_play_toggled(i, checked, b)
        )

        action_col.addWidget(mute_btn)
        action_col.addWidget(play_btn)
        action_row.addLayout(action_col)

        card_layout.addWidget(display, stretch=1)
        card_layout.addLayout(action_row)
        return card, display, mute_btn, play_btn

    # ------------------------------------------------------------------
    # 重ね先画面 / レイヤー (2枚目スライド)
    # ------------------------------------------------------------------
    def _create_overlay_page(self) -> QWidget:
        page = QWidget()
        root = QVBoxLayout(page)
        root.setContentsMargins(24, 20, 24, 20)
        root.setSpacing(16)

        # ヘッダ: 「重ね先」+ 戻るボタン
        header = QHBoxLayout()
        title = QLabel("重ね先")
        title.setObjectName("overlayPageTitle")

        self.back_btn = QPushButton("比較画面に戻る")
        self.back_btn.setObjectName("backToCompareBtn")
        self.back_btn.clicked.connect(lambda: self.page_stack.setCurrentIndex(0))

        header.addWidget(title)
        header.addStretch(1)
        header.addWidget(self.back_btn)
        root.addLayout(header)

        # 本体: 左に横並び2枚(画像1 / 画像2)、右に縦バー2本(y軸調整 / 透過度)
        middle = QHBoxLayout()
        middle.setSpacing(20)

        left_area = QVBoxLayout()
        left_area.setSpacing(16)

        cards_row = QHBoxLayout()
        cards_row.setSpacing(24)

        self.overlay_card_1, self.overlay_display_1 = self._create_overlay_card(
            1, "画像１（動画１）"
        )
        self.overlay_card_2, self.overlay_display_2 = self._create_overlay_card(
            2, "画像２（動画２）"
        )
        cards_row.addWidget(self.overlay_card_1, stretch=1)
        cards_row.addWidget(self.overlay_card_2, stretch=1)

        # 下側: 横長「スクロールバーでx軸調整」
        x_bar = QFrame()
        x_bar.setProperty("role", "axis-bar-box-horizontal")
        x_bar_layout = QHBoxLayout(x_bar)
        x_bar_layout.setContentsMargins(14, 8, 14, 8)
        x_bar_layout.setSpacing(12)

        x_caption = QLabel("スクロールバーでx軸調整")
        x_caption.setProperty("role", "axis-caption")

        self.x_offset_slider = QSlider(Qt.Orientation.Horizontal)
        self.x_offset_slider.setObjectName("xOffsetSlider")
        self.x_offset_slider.setRange(-200, 200)
        self.x_offset_slider.setValue(0)
        self.x_offset_slider.valueChanged.connect(self._on_overlay_offset_changed)

        self.x_value_label = QLabel("0 px")
        self.x_value_label.setProperty("role", "axis-caption")
        self.x_value_label.setFixedWidth(56)

        x_bar_layout.addWidget(x_caption)
        x_bar_layout.addWidget(self.x_offset_slider, stretch=1)
        x_bar_layout.addWidget(self.x_value_label)

        left_area.addLayout(cards_row, stretch=1)
        left_area.addWidget(x_bar)

        # 右側: 縦長バー2本「スクロールバーでy軸調整」「透過度」
        y_box, self.y_offset_slider, self.y_value_label = self._create_vertical_bar_box(
            caption="ス\nク\nロ\n│\nル\nバ\n│\nで\ny\n軸\n調\n整",
            slider_name="yOffsetSlider",
            min_val=-200,
            max_val=200,
            init_val=0,
            unit="px",
        )
        self.y_offset_slider.valueChanged.connect(self._on_overlay_offset_changed)

        opacity_box, self.opacity_slider, self.opacity_value_label = self._create_vertical_bar_box(
            caption="透\n過\n度",
            slider_name="opacitySlider",
            min_val=0,
            max_val=100,
            init_val=50,
            unit="%",
        )
        self.opacity_slider.valueChanged.connect(self._on_opacity_changed)

        middle.addLayout(left_area, stretch=1)
        middle.addWidget(y_box)
        middle.addWidget(opacity_box)

        root.addLayout(middle, stretch=1)
        return page

    def _create_overlay_card(self, index: int, text: str):
        card = QFrame()
        card.setObjectName(f"overlayCard{index}")
        card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)

        layout = QVBoxLayout(card)
        layout.setContentsMargins(12, 12, 12, 12)

        label = QLabel(text)
        label.setObjectName(f"overlayDisplay{index}")
        label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(label, stretch=1)
        return card, label

    def _create_vertical_bar_box(
        self,
        caption: str,
        slider_name: str,
        min_val: int,
        max_val: int,
        init_val: int,
        unit: str,
    ):
        box = QFrame()
        box.setProperty("role", "axis-bar-box-vertical")
        box.setFixedWidth(64)

        layout = QVBoxLayout(box)
        layout.setContentsMargins(6, 12, 6, 12)
        layout.setSpacing(8)
        layout.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        cap_label = QLabel(caption)
        cap_label.setProperty("role", "axis-vertical-caption")
        cap_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        slider = QSlider(Qt.Orientation.Vertical)
        slider.setObjectName(slider_name)
        slider.setRange(min_val, max_val)
        slider.setValue(init_val)

        val_label = QLabel(f"{init_val}{unit}")
        val_label.setProperty("role", "axis-vertical-caption")
        val_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        layout.addWidget(cap_label)
        layout.addWidget(slider, stretch=1, alignment=Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(val_label)
        return box, slider, val_label

    # ------------------------------------------------------------------
    # 右側開閉レイヤー (履歴表示 / パラメータ調整)
    # ------------------------------------------------------------------
    def _create_side_layer_panel(self) -> QFrame:
        panel = QFrame()
        panel.setObjectName("sideLayerPanel")
        panel.setFixedWidth(250)

        layout = QVBoxLayout(panel)
        layout.setContentsMargins(14, 16, 14, 16)
        layout.setSpacing(10)

        self.layer_title = QLabel("")
        self.layer_title.setObjectName("layerTitle")
        layout.addWidget(self.layer_title)

        self.layer_stack = QStackedWidget()

        # 履歴表示ページ
        history_page = QWidget()
        h_layout = QVBoxLayout(history_page)
        h_layout.setContentsMargins(0, 0, 0, 0)
        self.history_list = QListWidget()
        self.history_list.setObjectName("historyList")
        self.history_list.addItem("履歴データはまだありません")
        self.history_list.itemClicked.connect(
            lambda item: self.history_selected.emit(item.text())
        )
        h_layout.addWidget(self.history_list)

        # パラメータ調整ページ
        param_page = QWidget()
        p_layout = QVBoxLayout(param_page)
        p_layout.setContentsMargins(0, 0, 0, 0)
        p_layout.setSpacing(12)
        self.param_sliders = {}
        for key, label_text in (
            ("brightness", "明るさ"),
            ("contrast", "コントラスト"),
            ("saturation", "彩度"),
        ):
            row_label = QLabel(f"{label_text}: 0")
            slider = QSlider(Qt.Orientation.Horizontal)
            slider.setProperty("role", "param-slider")
            slider.setRange(-100, 100)
            slider.setValue(0)
            slider.valueChanged.connect(
                lambda val, k=key, lt=label_text, lbl=row_label: self._on_param_changed(
                    k, lt, val, lbl
                )
            )
            self.param_sliders[key] = (slider, row_label, label_text)
            p_layout.addWidget(row_label)
            p_layout.addWidget(slider)

        reset_btn = QPushButton("パラメータをリセット")
        reset_btn.setProperty("role", "control-btn")
        reset_btn.clicked.connect(self._reset_parameters)
        p_layout.addWidget(reset_btn)
        p_layout.addStretch(1)

        self.layer_stack.addWidget(history_page)  # 0
        self.layer_stack.addWidget(param_page)    # 1

        layout.addWidget(self.layer_stack, stretch=1)
        return panel

    # ------------------------------------------------------------------
    # 下部コントロールバー (同時再生・停止・ミュート・最初から・5段階速度)
    # ------------------------------------------------------------------
    def _create_bottom_control_bar(self) -> QFrame:
        bar = QFrame()
        bar.setObjectName("bottomControlBar")
        bar.setFixedHeight(52)

        layout = QHBoxLayout(bar)
        layout.setContentsMargins(16, 6, 16, 6)
        layout.setSpacing(10)

        self.restart_btn = QPushButton("最初から再生")
        self.restart_btn.setProperty("role", "control-btn")
        self.restart_btn.clicked.connect(self.restart_requested.emit)

        self.sync_play_btn = QPushButton("同時再生")
        self.sync_play_btn.setProperty("role", "control-btn")
        self.sync_play_btn.setCheckable(True)
        self.sync_play_btn.toggled.connect(self._on_sync_play_toggled)

        self.sync_mute_btn = QPushButton("同時ミュート")
        self.sync_mute_btn.setProperty("role", "control-btn")
        self.sync_mute_btn.setCheckable(True)
        self.sync_mute_btn.toggled.connect(self.sync_mute_toggled.emit)

        speed_label = QLabel("再生速度:")
        self.speed_combo = QComboBox()
        self.speed_combo.setObjectName("speedCombo")
        self.speed_combo.addItems(PLAYBACK_SPEEDS)
        self.speed_combo.setCurrentText("1.0x")
        self.speed_combo.currentTextChanged.connect(self._on_speed_changed)

        layout.addWidget(self.restart_btn)
        layout.addWidget(self.sync_play_btn)
        layout.addWidget(self.sync_mute_btn)
        layout.addSpacing(12)
        layout.addWidget(speed_label)
        layout.addWidget(self.speed_combo)
        layout.addStretch(1)
        return bar

    # ------------------------------------------------------------------
    # イベントハンドラ & 外部連携用メソッド
    # ------------------------------------------------------------------
    def _toggle_sidebar(self) -> None:
        self._sidebar_expanded = not self._sidebar_expanded
        self.sidebar.setFixedWidth(180 if self._sidebar_expanded else 58)
        for btn in self._sidebar_text_buttons:
            btn.setVisible(self._sidebar_expanded)

    def _toggle_layer_panel(self, target: str) -> None:
        is_history = target == "history"
        active_btn = self.history_btn if is_history else self.param_btn
        other_btn = self.param_btn if is_history else self.history_btn

        if active_btn.isChecked():
            other_btn.setChecked(False)
            self.layer_title.setText("履歴の表示" if is_history else "パラメータ調整")
            self.layer_stack.setCurrentIndex(0 if is_history else 1)
            self.side_layer_panel.setVisible(True)
            if is_history:
                self.history_requested.emit()
        else:
            self.side_layer_panel.setVisible(False)

    def _on_upload_clicked(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            "画像・動画を選択",
            "",
            "Media Files (*.png *.jpg *.jpeg *.bmp *.gif *.mp4 *.mov *.avi *.mkv);;All Files (*)",
        )
        if path:
            self.upload_requested.emit(path)

    def _on_download_clicked(self) -> None:
        path, _ = QFileDialog.getSaveFileName(
            self,
            "ファイルを保存",
            "",
            "PNG Image (*.png);;JPEG Image (*.jpg);;MP4 Video (*.mp4);;All Files (*)",
        )
        if path:
            self.download_requested.emit(path)

    def _on_sync_play_toggled(self, checked: bool) -> None:
        self.sync_play_btn.setText("同時停止" if checked else "同時再生")
        self.sync_play_toggled.emit(checked)

    def _on_individual_play_toggled(self, index: int, checked: bool, btn: QPushButton) -> None:
        btn.setText(f"{index}のみ停止" if checked else f"{index}のみ再生")
        self.media_play_toggled.emit(index, checked)

    def _on_speed_changed(self, text: str) -> None:
        self.playback_speed_changed.emit(float(text.rstrip("x")))

    def _on_overlay_offset_changed(self) -> None:
        x_val = self.x_offset_slider.value()
        y_val = self.y_offset_slider.value()
        self.x_value_label.setText(f"{x_val} px")
        self.y_value_label.setText(f"{y_val}px")
        self.overlay_offset_changed.emit(x_val, y_val)

    def _on_opacity_changed(self, val: int) -> None:
        self.opacity_value_label.setText(f"{val}%")
        self.overlay_opacity_changed.emit(val)

    def _on_param_changed(self, key: str, label_text: str, val: int, lbl: QLabel) -> None:
        lbl.setText(f"{label_text}: {val}")
        self.parameter_changed.emit(key, val)

    def _reset_parameters(self) -> None:
        for slider, _lbl, _lt in self.param_sliders.values():
            slider.setValue(0)

    def set_history_items(self, items: Iterable[str]) -> None:
        """state 担当等から履歴一覧を渡して表示を更新する用メソッド。"""
        self.history_list.clear()
        item_list = list(items)
        if not item_list:
            self.history_list.addItem("履歴データはまだありません")
            return
        self.history_list.addItems(item_list)


if __name__ == "__main__":
    # src/UI/main_window.py 単体での動作確認用
    app = QApplication([])
    window = IMCompareMainWindow()
    window.show()
    app.exec()