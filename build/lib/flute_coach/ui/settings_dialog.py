"""Settings window (opened from the Settings button): devices, tuning, listening."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QComboBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QHBoxLayout,
                               QLabel, QPushButton, QSlider, QSpinBox, QVBoxLayout)

from ..audio.devices import list_devices
from .cards import labelled, make_card


class SettingsDialog(QDialog):
    def __init__(self, parent, mic, tabla):
        super().__init__(parent)
        self.mic = mic
        self.tabla = tabla
        self.setWindowTitle("Settings")
        self.setModal(True)
        self.setMinimumWidth(500)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(18, 18, 18, 18)
        outer.setSpacing(14)

        card, v = make_card("Audio devices")
        self.in_combo = QComboBox()
        v.addWidget(labelled("Microphone", self.in_combo))
        self.out_combo = QComboBox()
        v.addWidget(labelled("Tabla output (use headphones)", self.out_combo))
        row = QHBoxLayout()
        self.refresh_btn = QPushButton("Refresh devices")
        self.refresh_btn.clicked.connect(self.refresh_devices)
        row.addWidget(self.refresh_btn)
        row.addStretch(1)
        v.addLayout(row)
        outer.addWidget(card)

        card, v = make_card("Tuning")
        self.a4_spin = QDoubleSpinBox()
        self.a4_spin.setRange(430.0, 450.0)
        self.a4_spin.setSingleStep(0.5)
        self.a4_spin.setValue(440.0)
        self.a4_spin.setSuffix(" Hz")
        v.addWidget(labelled("A4 reference pitch", self.a4_spin))
        outer.addWidget(card)

        card, v = make_card("Listening")
        self.offset_spin = QSpinBox()
        self.offset_spin.setRange(-300, 1000)
        self.offset_spin.setSuffix(" ms")
        self.offset_spin.valueChanged.connect(lambda ms: setattr(self.tabla, "extra_offset_s", ms / 1000.0))
        v.addWidget(labelled("Tabla sync offset (Bluetooth headphones: try 100 to 250 ms)", self.offset_spin))
        self.gate_slider = QSlider(Qt.Horizontal)
        self.gate_slider.setRange(-70, -20)
        self.gate_slider.setValue(-50)
        self.gate_label = QLabel()
        self.gate_label.setObjectName("muted")
        self.gate_slider.valueChanged.connect(self._on_gate)
        v.addWidget(labelled("Noise gate (left = more sensitive, right = less)", self.gate_slider))
        v.addWidget(self.gate_label)
        outer.addWidget(card)

        buttons = QDialogButtonBox(QDialogButtonBox.Close)
        buttons.rejected.connect(self.reject)
        outer.addWidget(buttons)

        self.refresh_devices()
        self._on_gate(self.gate_slider.value())

    def _on_gate(self, db: int) -> None:
        self.mic.gate_db = float(db)
        self.gate_label.setText(f"Gate at {db} dB. Quieter sound is ignored.")

    def refresh_devices(self) -> None:
        for combo, kind in ((self.in_combo, "input"), (self.out_combo, "output")):
            combo.clear()
            combo.addItem("System default", None)
            for idx, label in list_devices(kind):
                combo.addItem(label, idx)
