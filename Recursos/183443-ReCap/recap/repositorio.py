"""Acceso a PostgreSQL (esquema recap): datos maestros, capacidad, calendarios y asignaciones."""
from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path

import psycopg2

from .modelos import Calendario, Capacidad, Intervalo, Recurso, Turno

TABLAS = ("calendario", "turno", "dia_no_laboral", "recurso", "capacidad_recurso", "mantenimiento", "asignacion")

class Repositorio:
    def __init__(self, parametros: dict):
        self.conn = psycopg2.connect(**parametros, options="-c timezone=UTC")

    def cerrar(self):
        self.conn.close()

    @contextmanager
    def _cur(self):
        cur = self.conn.cursor()
        try:
            yield cur
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        finally:
            cur.close()

    # ------------------------------------------------------------ preparación
    def reiniciar_esquema(self):
        with self._cur() as cur:
            cur.execute("DROP SCHEMA IF EXISTS recap CASCADE")

    def ejecutar_sql(self, ruta):
        texto = Path(ruta).read_text(encoding="utf-8")
        with self._cur() as cur:
            cur.execute(texto)

    def contar_tablas(self) -> dict:
        conteo = {}
        with self._cur() as cur:
            for tabla in TABLAS:
                cur.execute(f"SELECT count(*) FROM recap.{tabla}")
                conteo[tabla] = cur.fetchone()[0]
        return conteo

    def listar_codigos(self) -> list:
        with self._cur() as cur:
            cur.execute("SELECT codigo FROM recap.recurso ORDER BY id")
            return [fila[0] for fila in cur.fetchall()]

    # ------------------------------------------------------------ lectura
    def existe_recurso(self, codigo) -> bool:
        with self._cur() as cur:
            cur.execute("SELECT 1 FROM recap.recurso WHERE codigo = %s", (codigo,))
            return cur.fetchone() is not None

    def existe_calendario(self, nombre) -> bool:
        with self._cur() as cur:
            cur.execute("SELECT 1 FROM recap.calendario WHERE nombre = %s", (nombre,))
            return cur.fetchone() is not None

    def obtener_recurso(self, codigo):
        """Devuelve el recurso con su calendario, capacidad, mantenimientos y asignaciones aprobadas."""
        with self._cur() as cur:
            cur.execute(
                "SELECT id, codigo, nombre, tipo, unidad_medida, estado, calendario_id "
                "FROM recap.recurso WHERE codigo = %s", (codigo,))
            fila = cur.fetchone()
            if fila is None:
                return None
            rid, cod, nombre, tipo, unidad, estado, cal_id = fila
            rec = Recurso(cod, nombre, tipo, unidad, estado)

            cur.execute(
                "SELECT capacidad_diaria, unidades_simultaneas, rendimiento "
                "FROM recap.capacidad_recurso WHERE recurso_id = %s", (rid,))
            cap = cur.fetchone()
            if cap:
                rec.capacidad = Capacidad(float(cap[0]), int(cap[1]), float(cap[2]))

            if cal_id is not None:
                cur.execute("SELECT nombre FROM recap.calendario WHERE id = %s", (cal_id,))
                cal = Calendario(cur.fetchone()[0])
                cur.execute(
                    "SELECT dia_semana, hora_inicio, hora_fin FROM recap.turno WHERE calendario_id = %s",
                    (cal_id,))
                cal.turnos = [Turno(int(d), hi, hf) for d, hi, hf in cur.fetchall()]
                cur.execute("SELECT fecha FROM recap.dia_no_laboral WHERE calendario_id = %s", (cal_id,))
                cal.dias_no_laborales = {f[0] for f in cur.fetchall()}
                rec.calendario = cal

            cur.execute("SELECT desde, hasta FROM recap.mantenimiento WHERE recurso_id = %s", (rid,))
            rec.mantenimientos = [Intervalo(d, h) for d, h in cur.fetchall()]

            cur.execute(
                "SELECT inicio, fin, carga FROM recap.asignacion "
                "WHERE recurso_id = %s AND estado = 'aprobada' ORDER BY inicio", (rid,))
            rec.asignaciones = [Intervalo(i, f, float(c)) for i, f, c in cur.fetchall()]
        return rec

    def asignaciones_afectadas(self, codigo, desde, hasta=None) -> list:
        """Asignaciones aprobadas que terminan después de `desde` (y empiezan antes de `hasta`, si se indica)."""
        with self._cur() as cur:
            cur.execute(
                "SELECT a.orden_codigo, a.ruta_codigo, a.inicio, a.fin "
                "FROM recap.asignacion a JOIN recap.recurso r ON r.id = a.recurso_id "
                "WHERE r.codigo = %s AND a.estado = 'aprobada' AND a.fin > %s "
                "AND (%s IS NULL OR a.inicio < %s) ORDER BY a.inicio",
                (codigo, desde, hasta, hasta))
            return [
                {"orden_codigo": o, "ruta_codigo": r, "inicio": i, "fin": f}
                for o, r, i, f in cur.fetchall()
            ]

    # ------------------------------------------------------------ escritura
    def crear_recurso(self, codigo, nombre, tipo, unidad_medida):
        with self._cur() as cur:
            cur.execute(
                "INSERT INTO recap.recurso (codigo, nombre, tipo, unidad_medida) VALUES (%s, %s, %s, %s)",
                (codigo, nombre, tipo, unidad_medida))

    def guardar_capacidad(self, codigo, capacidad_diaria, unidades_simultaneas, rendimiento):
        with self._cur() as cur:
            cur.execute(
                "INSERT INTO recap.capacidad_recurso (recurso_id, capacidad_diaria, unidades_simultaneas, rendimiento) "
                "SELECT id, %s, %s, %s FROM recap.recurso WHERE codigo = %s "
                "ON CONFLICT (recurso_id) DO UPDATE SET capacidad_diaria = EXCLUDED.capacidad_diaria, "
                "unidades_simultaneas = EXCLUDED.unidades_simultaneas, rendimiento = EXCLUDED.rendimiento",
                (capacidad_diaria, unidades_simultaneas, rendimiento, codigo))

    def guardar_calendario(self, nombre, turnos, dias):
        """Crea o reemplaza un calendario. `dias` es una lista de (fecha, motivo)."""
        with self._cur() as cur:
            cur.execute(
                "INSERT INTO recap.calendario (nombre) VALUES (%s) "
                "ON CONFLICT (nombre) DO UPDATE SET nombre = EXCLUDED.nombre RETURNING id", (nombre,))
            cid = cur.fetchone()[0]
            cur.execute("DELETE FROM recap.turno WHERE calendario_id = %s", (cid,))
            cur.execute("DELETE FROM recap.dia_no_laboral WHERE calendario_id = %s", (cid,))
            for t in turnos:
                cur.execute(
                    "INSERT INTO recap.turno (calendario_id, dia_semana, hora_inicio, hora_fin) "
                    "VALUES (%s, %s, %s, %s)", (cid, t.dia_semana, t.hora_inicio, t.hora_fin))
            for fecha, motivo in dias:
                cur.execute(
                    "INSERT INTO recap.dia_no_laboral (calendario_id, fecha, motivo) VALUES (%s, %s, %s)",
                    (cid, fecha, motivo))

    def vincular_calendario(self, codigo, nombre):
        with self._cur() as cur:
            cur.execute(
                "UPDATE recap.recurso SET calendario_id = (SELECT id FROM recap.calendario WHERE nombre = %s) "
                "WHERE codigo = %s", (nombre, codigo))

    def cambiar_estado(self, codigo, estado):
        with self._cur() as cur:
            cur.execute("UPDATE recap.recurso SET estado = %s WHERE codigo = %s", (estado, codigo))

    def programar_mantenimiento(self, codigo, tipo, desde, hasta):
        with self._cur() as cur:
            cur.execute(
                "INSERT INTO recap.mantenimiento (recurso_id, tipo, desde, hasta) "
                "SELECT id, %s, %s, %s FROM recap.recurso WHERE codigo = %s", (tipo, desde, hasta, codigo))

    def crear_asignacion(self, codigo, orden, ruta, inicio, fin, carga, estado):
        with self._cur() as cur:
            cur.execute(
                "INSERT INTO recap.asignacion (recurso_id, orden_codigo, ruta_codigo, inicio, fin, carga, estado) "
                "SELECT id, %s, %s, %s, %s, %s, %s FROM recap.recurso WHERE codigo = %s",
                (orden, ruta, inicio, fin, carga, estado, codigo))
