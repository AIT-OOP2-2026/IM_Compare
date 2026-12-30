import os
import shutil
from pathlib import Path
from PySide6.QtWidgets import QFileDialog


# プロジェクトのルートフォルダ
PROJECT_DIR = Path(__file__).resolve().parents[2]

# 保存先フォルダ
IMAGE_DIR = PROJECT_DIR / "media" / "images"
VIDEO_DIR = PROJECT_DIR / "media" / "videos"


# 対応する画像形式
IMAGE_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp"
}

# 対応する動画形式
VIDEO_EXTENSIONS = {
    ".mp4", ".mov", ".avi", ".mkv", ".wmv"
}


def select_media_file(parent=None):
    """画像または動画ファイルを選択する"""

    file_path, _ = QFileDialog.getOpenFileName(
        parent,
        "画像・動画を選択",
        "",
        "メディアファイル (*.png *.jpg *.jpeg *.gif *.bmp *.webp "
        "*.mp4 *.mov *.avi *.mkv *.wmv);;"
        "すべてのファイル (*)"
    )

    if not file_path:
        return None

    if not os.path.isfile(file_path):
        raise FileNotFoundError("ファイルが見つかりません。")

    extension = Path(file_path).suffix.lower()

    if extension in IMAGE_EXTENSIONS:
        media_type = "image"
    elif extension in VIDEO_EXTENSIONS:
        media_type = "video"
    else:
        raise ValueError("対応していないファイル形式です。")

    return {
        "path": file_path,
        "name": os.path.basename(file_path),
        "type": media_type
    }


def save_media_file(file_info):
    """選択したファイルをアプリ内にコピーする"""

    if not file_info:
        return None

    source = Path(file_info["path"])

    if not source.is_file():
        raise FileNotFoundError("元のファイルが見つかりません。")

    extension = source.suffix.lower()

    if extension in IMAGE_EXTENSIONS:
        save_dir = IMAGE_DIR
    elif extension in VIDEO_EXTENSIONS:
        save_dir = VIDEO_DIR
    else:
        raise ValueError("対応していないファイル形式です。")

    save_dir.mkdir(parents=True, exist_ok=True)

    # 同名ファイルがある場合は別名にする
    destination = save_dir / source.name
    count = 1

    while destination.exists():
        destination = save_dir / f"{source.stem}_{count}{extension}"
        count += 1

    shutil.copy2(source, destination)

    return {
        "path": str(destination),
        "name": destination.name,
        "type": file_info["type"]
    }


class MediaFiles:
    """比較する2つの画像・動画ファイルを管理する"""

    def __init__(self):
        self.file_a = None
        self.file_b = None

    def set_file(self, slot, file_info):
        """AまたはBにファイル情報を登録する"""

        if slot not in ("A", "B"):
            raise ValueError("slotはAまたはBを指定してください。")

        if file_info is not None:
            if not isinstance(file_info, dict):
                raise TypeError("ファイル情報が正しくありません。")

            if file_info.get("type") not in ("image", "video"):
                raise ValueError("対応していないファイル形式です。")

            if not os.path.isfile(file_info.get("path", "")):
                raise FileNotFoundError("ファイルが見つかりません。")

        other_file = self.file_b if slot == "A" else self.file_a

        # AとBの種類が違う場合は登録しない
        if file_info is not None and other_file is not None:
            if file_info["type"] != other_file["type"]:
                raise ValueError(
                    "画像と動画は組み合わせて比較できません。"
                )

        if slot == "A":
            self.file_a = file_info
        else:
            self.file_b = file_info

    def select_and_set_file(self, slot, parent=None):
        """ファイル選択・保存・A/Bへの登録をまとめて行う"""

        if slot not in ("A", "B"):
            raise ValueError("slotはAまたはBを指定してください。")

        # ファイルを選択
        file_info = select_media_file(parent)

        if file_info is None:
            return None

        # もう一方のファイルと種類を確認
        other_file = self.file_b if slot == "A" else self.file_a

        if other_file is not None:
            if file_info["type"] != other_file["type"]:
                raise ValueError(
                    "画像と動画は組み合わせて比較できません。"
                )

        # アプリ内にコピー
        saved_file = save_media_file(file_info)

        # AまたはBに登録
        self.set_file(slot, saved_file)

        return saved_file

    def get_files(self):
        """AとBのファイル情報を取得する"""

        return {
            "A": self.file_a,
            "B": self.file_b
        }

    def clear_file(self, slot):
        """AまたはBの登録情報を削除する"""

        if slot == "A":
            self.file_a = None
        elif slot == "B":
            self.file_b = None
        else:
            raise ValueError("slotはAまたはBを指定してください。")