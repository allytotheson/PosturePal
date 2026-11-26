"""Standalone fixture recorder: python -m posturepal.trials."""
import csv
import json
import math
import time
import uuid
from pathlib import Path
from dataclasses import asdict


def score(rows, references):
    result = {}
    for i, name in enumerate(('upper', 'lower')):
        values = [(r[0], r[i+1]) for r in rows]
        errors = [v-references[i] for _, v in values]
        if not errors:
            continue
        mean = lambda xs: sum(xs)/len(xs)
        first = [v for t,v in values if t < 10]
        last = [v for t,v in values if t >= 290]
        result[name] = dict(mean_error=mean(errors), mae=mean([abs(e) for e in errors]),
            rmse=math.sqrt(mean([e*e for e in errors])), max_error=max(map(abs,errors)),
            drift=mean(last)-mean(first) if first and last else None)
    result['buzz_samples'] = sum(bool(r[3]) for r in rows)
    result['samples'] = len(rows)
    return result


def main():
    from PySide6.QtWidgets import QApplication, QWidget, QVBoxLayout, QPushButton, QLabel, QComboBox, QLineEdit, QMessageBox, QInputDialog, QPlainTextEdit
    from PySide6.QtCore import QTimer
    from .transport import BluetoothTransport
    from .domain import Settings
    app = QApplication([])
    class Window(QWidget):
        def __init__(self):
            super().__init__()
            self.setWindowTitle('PosturePal fixture trials')
            self.layout = QVBoxLayout(self)
            self.ble = BluetoothTransport(self)
            self.active = False
            self.frame = None
            self.last = 0
            self.target = None
            self.settings = Settings(15,15,20000,4,4)
            self.session = uuid.uuid4().hex
            self.layout.addWidget(QLabel('Close the companion app before connecting. Calibrate straight once per session.'))
            self.devices = QComboBox(); self.layout.addWidget(self.devices)
            self.button('Scan', self.ble.scan)
            self.button('Connect', self.connect_device)
            self.button('Disconnect', self.ble.disconnect_device)
            self.command = QLineEdit(); self.command.setPlaceholderText('Mounting command: axes +Y +Z, mount-ok, status'); self.layout.addWidget(self.command)
            self.button('Send command', lambda: self.ble.command(self.command.text()))
            self.button('Apply 15° / 4° recovery / 20 seconds', lambda: self.ble.request_settings('trials',self.settings))
            self.button('Calibrate straight (new session)', self.calibrate)
            self.refs=[]
            for name in ('Upper reference angle', 'Lower reference angle'):
                self.layout.addWidget(QLabel(name))
                box=QComboBox(); box.setEditable(True); box.addItems(['0','-30','-20','-10','10','20','30']); self.layout.addWidget(box); self.refs.append(box)
            self.button('Start at neutral',self.start)
            self.button('At target angle',self.at_target)
            self.button('Abort',lambda:self.finish('aborted'))
            self.status=QLabel('Disconnected'); self.layout.addWidget(self.status)
            self.output=QLabel(''); self.output.setWordWrap(True); self.layout.addWidget(self.output)
            self.results=QPlainTextEdit(); self.results.setReadOnly(True)
            self.results.setPlaceholderText('Completed trial results remain here.')
            self.layout.addWidget(self.results)
            self.ble.devices_found.connect(self.found)
            self.ble.frame.connect(self.reading)
            self.ble.error.connect(self.show_error)
            self.ble.connection.connect(self.connection_changed)
            self.ble.event.connect(lambda e: self.output.setText(str(e)) if not self.active else None)
            self.ble.finished.connect(self.refresh_status)
            self.timer=QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(200)
        def connect_device(self):
            device = self.devices.currentData()
            if device is None:
                raise ValueError('Scan and select PosturePal first.')
            self.output.setText('')
            self.ble.connect_device(device)
            self.status.setText('Connecting — waiting for firmware status…')
        def show_error(self, message):
            # Preserve the original failure when transport cleanup also reports disconnect.
            self.output.setText(self.output.text() + '\n' + message)
        def connection_changed(self, connected):
            if not connected:
                self.finish('disconnected')
                self.frame = None
            self.refresh_status()
        def refresh_status(self):
            if not self.ble.connected:
                self.status.setText('Disconnected')
            elif self.ble.state not in ('MONITORING', 'ALERT'):
                self.status.setText('Connected · ' + self.ble.state + ' · complete mounting/calibration before trials')
            else:
                self.status.setText('Connected · ' + self.ble.state)
        def button(self,text,fn):
            b=QPushButton(text); self.layout.addWidget(b)
            def run():
                try: fn()
                except Exception as e: QMessageBox.warning(self,'Trial',str(e))
            b.clicked.connect(run)
        def found(self,devices):
            self.devices.clear()
            for d in devices:self.devices.addItem(d.name or d.address,d)
        def calibrate(self):
            self.finish('calibration changed'); self.session=uuid.uuid4().hex; self.ble.calibrate()
        def start(self):
            if self.active: raise ValueError('Finish the current trial first')
            f=self.frame
            if not f or time.monotonic()-self.last>3.5 or f.buzz is not False or max(abs(f.upper_deg),abs(f.lower_deg))>4 or self.ble.settings!=self.settings or None in self.ble.baseline:
                raise ValueError('Connect, confirm settings, calibrate, and return both regions to neutral with buzz=0.')
            self.references=tuple(float(b.currentText()) for b in self.refs)
            if any(not math.isfinite(v) or abs(v)>90 for v in self.references):raise ValueError('Enter finite angles within ±90°')
            self.folder=Path.home()/'PosturePal Trials'/self.session/uuid.uuid4().hex
            self.folder.mkdir(parents=True)
            self.file=(self.folder/'samples.csv').open('w',newline='')
            self.writer=csv.writer(self.file); self.writer.writerow(['elapsed','phase','receipt_time','upper_reference','lower_reference','upper','lower','buzz','state'])
            self.started=time.monotonic(); self.target=None; self.rows=[]; self.active=True; self.baseline=self.ble.baseline
        def at_target(self):
            if self.active and self.target is None:self.target=time.monotonic()+5
        def reading(self,f):
            self.frame=f; self.last=time.monotonic()
            self.status.setText(f'Upper {f.upper_deg:.2f}°   Lower {f.lower_deg:.2f}°   buzz={int(bool(f.buzz))}')
            if not self.active:return
            t=self.last-self.target if self.target else -1
            self.writer.writerow([self.last-self.started,'measure' if t>=0 else 'transition',f.received_at,*self.references,f.upper_deg,f.lower_deg,f.buzz,f.device_status]); self.file.flush()
            if 0<=t<300:self.rows.append((t,f.upper_deg,f.lower_deg,f.buzz))
        def tick(self):
            if not self.active:return
            if time.monotonic()-self.last>3.5 or self.ble.state not in ('MONITORING','ALERT') or self.ble.settings!=self.settings or self.ble.baseline!=self.baseline:self.finish('interrupted'); return
            if self.target:
                remaining=300-(time.monotonic()-self.target)
                self.output.setText(f'{max(0,remaining):.0f} seconds remaining')
                if remaining<=0:self.finish('complete')
        def finish(self,reason):
            if not self.active:return
            self.active=False; self.file.close()
            result=dict(status=reason,references=self.references,settings=asdict(self.settings),baseline=self.baseline,results=score(self.rows,self.references))
            if reason=='complete':
                result['fixture_fixed']=QMessageBox.question(self,'Reference check','Did the fixture stay fixed, with the reference angles confirmed?')==QMessageBox.Yes
                result['vibration'],_=QInputDialog.getItem(self,'Motor observation','Vibration observed?', ['Not checked','Yes','No'],0,False)
                result['notes'],_=QInputDialog.getText(self,'Notes','Trial notes')
            (self.folder/'result.json').write_text(json.dumps(result,indent=2))
            self.results.setPlainText('Trial: '+reason+'\n'+json.dumps(result['results'],indent=2)+'\nSaved: '+str(self.folder))
        def closeEvent(self,event):
            self.finish('closed'); self.ble.shutdown(); event.accept()
    w=Window(); w.resize(600,700); w.show(); return app.exec()

if __name__=='__main__':
    raise SystemExit(main())
