"""Write a previewed workbook revision on disk and recover an interrupted save."""

import os
from pathlib import Path
import stat
import tempfile

import indexer


def pending(ws):
    with ws.db() as db:
        return db.execute(
            "SELECT * FROM drafts WHERE state='writing' "
            "AND json_extract(data,'$.planMaster')='local'"
        ).fetchone()


def write(ws, path, draft, state, base, after, patch, conflict):
    previous = pending(ws)
    if previous and previous['id'] != draft:
        raise conflict('В плане есть незавершённое сохранение. Сначала откройте и повторите его.')
    raw = path.read_bytes()
    current = indexer.sha(raw)
    if state == 'writing' and current == after:
        return
    if current != base:
        raise conflict('Локальный план изменился после предпросмотра. Подготовьте запись заново.')
    updated = patch(raw)
    if indexer.sha(updated) != after:
        raise conflict('Состав предпросмотра изменился. Подготовьте запись заново.')
    if updated == raw:
        return

    ws.backup('local-plan-before-save', raw)
    with ws.db() as db:
        db.execute("UPDATE drafts SET state='writing' WHERE id=?", (draft,))
    mode = stat.S_IMODE(path.stat().st_mode)
    try:
        with tempfile.NamedTemporaryFile(dir=path.parent, prefix='.orchestra-plan-', delete=False) as stream:
            temporary = Path(stream.name)
            os.fchmod(stream.fileno(), mode)
            stream.write(updated)
            stream.flush()
            os.fsync(stream.fileno())
        if path.read_bytes() != raw:
            with ws.db() as db:
                db.execute("UPDATE drafts SET state='preview' WHERE id=?", (draft,))
            raise conflict('Файл изменился во время сохранения. Подготовьте запись заново.')
        os.replace(temporary, path)
        if indexer.sha(path.read_bytes()) != after:
            raise conflict('Проверка локальной записи не совпала. Исходная версия сохранена в резерве.')
    finally:
        if 'temporary' in locals():
            temporary.unlink(missing_ok=True)
