import json
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List, Optional

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import (
    QApplication,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QSpinBox,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QFileDialog,
)


@dataclass
class MacroStep:
    action: str
    params: Dict[str, Any]


class MacroEngine:
    """Simple desktop macro runner with optional browser-tab activation support."""

    def __init__(self, log_callback):
        self.log = log_callback
        self.pyautogui = None
        self.pygetwindow = None

    def _ensure_deps(self) -> bool:
        try:
            import pyautogui  # type: ignore

            self.pyautogui = pyautogui
            self.pyautogui.FAILSAFE = True
        except Exception as error:
            self.log(f"[오류] pyautogui import 실패: {error}")
            return False

        try:
            import pygetwindow as gw  # type: ignore

            self.pygetwindow = gw
        except Exception as error:
            self.log(f"[경고] pygetwindow 미설치, 브라우저 탭 활성화 기능 제한: {error}")
            self.pygetwindow = None
        return True

    def run(self, steps: List[MacroStep]) -> None:
        if not self._ensure_deps():
            return

        self.log("[시작] 매크로 실행 시작")
        for idx, step in enumerate(steps, start=1):
            self.log(f"[단계 {idx}] {step.action}")
            try:
                if step.action == "이미지 찾기":
                    self.find_image(**step.params)
                elif step.action == "마우스 클릭":
                    self.mouse_click(**step.params)
                elif step.action == "키보드 입력":
                    self.keyboard_input(**step.params)
                elif step.action == "대기":
                    self.wait(**step.params)
                elif step.action == "브라우저 탭 찾기":
                    self.focus_browser_tab(**step.params)
                else:
                    self.log(f"[경고] 미구현 액션: {step.action}")
            except Exception as error:
                self.log(f"[오류] 단계 실패: {error}")
                break
        self.log("[종료] 매크로 실행 종료")

    def find_image(self, image_path: str, confidence: float = 0.8, timeout: int = 5):
        if not image_path:
            raise ValueError("이미지 경로가 비어있습니다.")

        start = time.time()
        pos = None
        while time.time() - start <= timeout:
            pos = self.pyautogui.locateCenterOnScreen(image_path, confidence=confidence)
            if pos:
                self.log(f"[성공] 이미지 발견: {pos}")
                return pos
            time.sleep(0.2)

        raise RuntimeError(f"{timeout}초 내 이미지를 찾지 못했습니다: {image_path}")

    def mouse_click(self, x: Optional[int] = None, y: Optional[int] = None):
        if x is None or y is None:
            self.pyautogui.click()
            self.log("[실행] 현재 위치 클릭")
            return
        self.pyautogui.click(x=x, y=y)
        self.log(f"[실행] 좌표 클릭: ({x}, {y})")

    def keyboard_input(self, text: str, interval: float = 0.02):
        self.pyautogui.write(text, interval=interval)
        self.log(f"[실행] 텍스트 입력: {text}")

    def wait(self, seconds: float):
        self.log(f"[실행] {seconds}초 대기")
        time.sleep(seconds)

    def focus_browser_tab(self, browser_title_hint: str, tab_keyword: str, hotkey: str = "ctrl+l"):
        """Activate browser window then search keyword and confirm.

        This is a practical workaround for tab search automation using shortcut + typing.
        """
        if self.pygetwindow:
            candidates = [
                w for w in self.pygetwindow.getAllTitles() if browser_title_hint.lower() in w.lower()
            ]
            if not candidates:
                raise RuntimeError(f"브라우저 윈도우를 찾을 수 없습니다: {browser_title_hint}")

            window_title = candidates[0]
            window = self.pygetwindow.getWindowsWithTitle(window_title)[0]
            window.activate()
            time.sleep(0.3)
            self.log(f"[실행] 브라우저 활성화: {window_title}")

        keys = [k.strip() for k in hotkey.split("+") if k.strip()]
        if len(keys) > 1:
            self.pyautogui.hotkey(*keys)
        elif keys:
            self.pyautogui.press(keys[0])

        time.sleep(0.1)
        self.pyautogui.write(tab_keyword, interval=0.02)
        self.pyautogui.press("enter")
        self.log(f"[실행] 탭/주소 검색 후 이동: {tab_keyword}")


class OptionPanel(QWidget):
    ACTION_PRESETS: Dict[str, Dict[str, Any]] = {
        "이미지 찾기": {"image_path": "sample.png", "confidence": 0.8, "timeout": 5},
        "마우스 클릭": {"x": None, "y": None},
        "키보드 입력": {"text": "", "interval": 0.02},
        "대기": {"seconds": 1.0},
        "브라우저 탭 찾기": {
            "browser_title_hint": "Chrome",
            "tab_keyword": "Gmail",
            "hotkey": "ctrl+l",
        },
    }

    def __init__(self, on_action_changed):
        super().__init__()
        self.on_action_changed = on_action_changed
        self.inputs: Dict[str, QWidget] = {}

        layout = QVBoxLayout()
        layout.setSpacing(12)

        title = QLabel("옵션 설정 패널")
        title.setStyleSheet("font-size: 20px; font-weight: bold; color: #4CAF50;")
        layout.addWidget(title)

        layout.addWidget(self.section_label("매크로 단계 설정"))
        layout.addWidget(QLabel("동작 유형"))
        self.action_type = QComboBox()
        self.action_type.addItems(list(self.ACTION_PRESETS.keys()))
        self.action_type.currentTextChanged.connect(self._rebuild_form)
        self.action_type.currentTextChanged.connect(self.on_action_changed)
        layout.addWidget(self.action_type)

        self.dynamic_form = QVBoxLayout()
        layout.addLayout(self.dynamic_form)

        btns = QHBoxLayout()
        self.apply_preset_btn = QPushButton("옵션 자동 설정")
        self.apply_preset_btn.clicked.connect(self.apply_preset)
        btns.addWidget(self.apply_preset_btn)
        layout.addLayout(btns)

        layout.addStretch()
        self.setLayout(layout)
        self._rebuild_form(self.action_type.currentText())

    def section_label(self, text: str):
        label = QLabel(text)
        label.setStyleSheet("font-size: 15px; font-weight: bold; color: #4CAF50; margin-top: 8px;")
        return label

    def _clear_layout(self, target_layout: QVBoxLayout):
        while target_layout.count():
            item = target_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    def _rebuild_form(self, action: str):
        self._clear_layout(self.dynamic_form)
        self.inputs.clear()

        preset = self.ACTION_PRESETS[action]
        self.dynamic_form.addWidget(self.section_label(f"{action} 설정"))

        for key, value in preset.items():
            self.dynamic_form.addWidget(QLabel(key))
            if isinstance(value, float):
                box = QLineEdit(str(value))
            elif isinstance(value, int):
                spin = QSpinBox()
                spin.setMaximum(99999)
                spin.setValue(value)
                box = spin
            elif value is None:
                box = QLineEdit("")
                box.setPlaceholderText("비우면 현재 마우스 위치")
            else:
                box = QLineEdit(str(value))
            self.inputs[key] = box
            self.dynamic_form.addWidget(box)

    def apply_preset(self):
        action = self.action_type.currentText()
        preset = self.ACTION_PRESETS[action]
        for key, value in preset.items():
            widget = self.inputs[key]
            if isinstance(widget, QSpinBox):
                widget.setValue(int(value))
            elif isinstance(widget, QLineEdit):
                widget.setText("" if value is None else str(value))

    def collect_params(self) -> Dict[str, Any]:
        params: Dict[str, Any] = {}
        for key, widget in self.inputs.items():
            if isinstance(widget, QSpinBox):
                params[key] = widget.value()
            elif isinstance(widget, QLineEdit):
                raw = widget.text().strip()
                if raw == "":
                    params[key] = None
                else:
                    params[key] = self._convert_value(raw)
        return params

    def _convert_value(self, value: str) -> Any:
        lowered = value.lower()
        if lowered in {"none", "null"}:
            return None
        try:
            if "." in value:
                return float(value)
            return int(value)
        except ValueError:
            return value


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("AI 매크로 매니저")
        self.resize(1200, 800)
        self.setStyleSheet("background-color: #1e1e1e; color: #fff;")

        self.engine = MacroEngine(self.log)
        self.steps: List[MacroStep] = []

        main_widget = QWidget()
        main_layout = QVBoxLayout(main_widget)
        center_layout = QHBoxLayout()

        self.step_list = QListWidget()
        self.step_list.setStyleSheet("background: #2a2a2a; color: #fff;")
        self.step_list.setFixedWidth(260)
        center_layout.addWidget(self.step_list)

        preview = QLabel("화면 미리보기\n(실행은 실제 화면을 대상으로 동작)")
        preview.setStyleSheet("background: #2a2a2a; color: #fff; border: 1px solid #333;")
        preview.setAlignment(Qt.AlignCenter)
        preview.setFixedWidth(400)
        center_layout.addWidget(preview)

        self.option_panel = OptionPanel(self._on_action_changed)
        scroll = QScrollArea()
        scroll.setWidget(self.option_panel)
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("background: #2a2a2a; border: none;")
        scroll.setFixedWidth(420)
        center_layout.addWidget(scroll)
        main_layout.addLayout(center_layout)

        action_buttons = QHBoxLayout()
        add_btn = QPushButton("단계 추가")
        add_btn.clicked.connect(self.add_step)
        action_buttons.addWidget(add_btn)

        run_btn = QPushButton("매크로 실행")
        run_btn.clicked.connect(self.run_macro)
        action_buttons.addWidget(run_btn)

        save_btn = QPushButton("시나리오 저장")
        save_btn.clicked.connect(self.save_scenario)
        action_buttons.addWidget(save_btn)

        load_btn = QPushButton("시나리오 불러오기")
        load_btn.clicked.connect(self.load_scenario)
        action_buttons.addWidget(load_btn)

        main_layout.addLayout(action_buttons)

        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setStyleSheet("background: #111; color: #4CAF50; font-family: Consolas;")
        self.log_text.setFixedHeight(160)
        main_layout.addWidget(self.log_text)

        self.setCentralWidget(main_widget)

    def _on_action_changed(self, _: str):
        self.log("[정보] 액션 변경: 입력 항목 자동 전환")

    def add_step(self):
        action = self.option_panel.action_type.currentText()
        params = self.option_panel.collect_params()
        step = MacroStep(action=action, params=params)
        self.steps.append(step)
        self.step_list.addItem(f"{len(self.steps)}. {action} | {params}")

    def run_macro(self):
        if not self.steps:
            QMessageBox.information(self, "알림", "실행할 단계를 먼저 추가하세요.")
            return
        self.engine.run(self.steps)

    def save_scenario(self):
        path, _ = QFileDialog.getSaveFileName(self, "저장", "scenario.json", "JSON Files (*.json)")
        if not path:
            return
        payload = [asdict(step) for step in self.steps]
        Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        self.log(f"[저장] {path}")

    def load_scenario(self):
        path, _ = QFileDialog.getOpenFileName(self, "불러오기", "", "JSON Files (*.json)")
        if not path:
            return
        payload = json.loads(Path(path).read_text(encoding="utf-8"))
        self.steps = [MacroStep(**item) for item in payload]
        self.step_list.clear()
        for i, step in enumerate(self.steps, start=1):
            self.step_list.addItem(f"{i}. {step.action} | {step.params}")
        self.log(f"[불러오기] {path}")

    def log(self, message: str):
        self.log_text.append(message)


def main():
    app = QApplication(sys.argv)
    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#1e1e1e"))
    palette.setColor(QPalette.Base, QColor("#2a2a2a"))
    palette.setColor(QPalette.Text, QColor("#fff"))
    palette.setColor(QPalette.Button, QColor("#3c3c3c"))
    palette.setColor(QPalette.Highlight, QColor("#4CAF50"))
    app.setPalette(palette)

    window = MainWindow()
    window.show()
    sys.exit(app.exec_())


if __name__ == "__main__":
    main()
