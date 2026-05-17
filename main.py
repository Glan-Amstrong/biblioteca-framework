#!/usr/bin/env python3
"""
============================================================
FRAMEWORK DE CALIDAD - BIBLIOTECA UNISABANETA
Orquestador principal: poblamiento, validacion y migracion
Autor: Manolo Pajaro Borras
Fecha: 2026
============================================================
"""

import os
import sys
import json
import random
import logging
from datetime import datetime, date, timedelta
from pathlib import Path

try:
    import psycopg
    from psycopg.rows import dict_row
    PSYCOPG_VERSION = 3
except ImportError:
    try:
        import psycopg2
        from psycopg2.extras import RealDictCursor
        PSYCOPG_VERSION = 2
    except ImportError:
        print("Instala psycopg: pip install psycopg[binary]")
        sys.exit(1)

try:
    from faker import Faker
except ImportError:
    print("Instala faker: pip install faker")
    sys.exit(1)

try:
    from pymongo import MongoClient
except ImportError:
    print("Instala pymongo: pip install pymongo")
    MongoClient = None

# ── Rutas ────────────────────────────────────────────────────
BASE_DIR   = Path(__file__).parent
SQL_DIR    = BASE_DIR / "sql"
CONFIG_DIR = BASE_DIR / "config"
LOG_DIR    = BASE_DIR / "logs"
LOG_DIR.mkdir(exist_ok=True)

# ── Logging ──────────────────────────────────────────────────
log_filename = LOG_DIR / f"reporte_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(log_filename, encoding="utf-8"),
        logging.StreamHandler(sys.stdout),
    ]
)
log = logging.getLogger("BibliotecaFramework")

# ── Config ───────────────────────────────────────────────────
DB_HOST     = "localhost"
DB_PORT     = 5433
DB_NAME     = "biblioteca_db"
DB_USER     = "postgres"
DB_PASSWORD = "a"
MONGO_URI   = "mongodb://localhost:27017/"
MONGO_DB    = "biblioteca_nosql"


# ══════════════════════════════════════════════════════════════
# CLASE: PostgreSQL Manager (compatible psycopg2 y psycopg3)
# ══════════════════════════════════════════════════════════════
class PostgreSQLManager:
    def __init__(self):
        self.conn = None

    def conectar(self):
        try:
            if PSYCOPG_VERSION == 3:
                self.conn = psycopg.connect(
                    host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                    user=DB_USER, password=DB_PASSWORD,
                    row_factory=dict_row
                )
                self.conn.autocommit = False
            else:
                self.conn = psycopg2.connect(
                    host=DB_HOST, port=DB_PORT, dbname=DB_NAME,
                    user=DB_USER, password=DB_PASSWORD
                )
                self.conn.autocommit = False
            log.info(f"Conexion a PostgreSQL exitosa (psycopg{PSYCOPG_VERSION}).")
        except Exception as e:
            log.error(f"Error al conectar a PostgreSQL: {e}")
            raise

    def ejecutar_script(self, ruta_sql: Path):
        sql_text = ruta_sql.read_text(encoding="utf-8")
        with self.conn.cursor() as cur:
            cur.execute(sql_text)
        self.conn.commit()
        log.info(f"Script ejecutado: {ruta_sql.name}")

    def ejecutar_query(self, query: str, params=None, fetch=False):
        if PSYCOPG_VERSION == 3:
            with self.conn.cursor() as cur:
                cur.execute(query, params)
                if fetch:
                    rows = cur.fetchall()
                    self.conn.commit()
                    return rows
            self.conn.commit()
        else:
            with self.conn.cursor(cursor_factory=RealDictCursor) as cur:
                cur.execute(query, params)
                if fetch:
                    rows = cur.fetchall()
                    self.conn.commit()
                    return [dict(r) for r in rows]
            self.conn.commit()

    def cerrar(self):
        if self.conn:
            self.conn.close()
            log.info("Conexion a PostgreSQL cerrada.")


# ══════════════════════════════════════════════════════════════
# FASE A: POBLAMIENTO MASIVO
# ══════════════════════════════════════════════════════════════
class PobladorMasivo:
    N = 250

    def __init__(self, pg: PostgreSQLManager):
        self.pg   = pg
        self.fake = Faker("es_MX")

    def poblar(self):
        log.info(f"Iniciando poblamiento masivo: {self.N} registros por tabla...")
        self._poblar_biblioteca_data()
        self._poblar_prestamos_crudos()
        self._poblar_inventario_sedes()
        self._poblar_resenias()
        log.info(f"Poblamiento masivo completado ({self.N * 4} registros en total).")

    CATEGORIAS = [
        "Ciencia|Libros sobre descubrimientos cientificos modernos",
        "Historia|Narrativa de eventos historicos mundiales",
        "Tecnologia|Desarrollo de software y sistemas",
        "Literatura|Novelas y cuentos clasicos y contemporaneos",
        "Filosofia|Pensamiento critico y corrientes filosoficas",
    ]
    EDITORIALES = ["Planeta", "Anagrama", "Alfaguara", "Norma", "Paidos", "Oceano"]

    def _poblar_biblioteca_data(self):
        rows = []
        for _ in range(self.N):
            rows.append((
                self.fake.sentence(nb_words=4).rstrip("."),
                self.fake.name(),
                random.choice(self.CATEGORIAS),
                random.choice(self.EDITORIALES) + " - " + self.fake.city(),
                str(self.fake.date_between(date(1900, 1, 1), date(2024, 12, 31))),
            ))
        with self.pg.conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO Biblioteca_Data (titulo_libro, autor_nombre, categoria_y_descripcion, editorial_info, fecha_publicacion) VALUES (%s, %s, %s, %s, %s)",
                rows,
            )
        self.pg.conn.commit()
        log.info(f"  Biblioteca_Data: {self.N} registros.")

    def _poblar_prestamos_crudos(self):
        rows = []
        for i in range(self.N):
            num_libros = random.randint(1, 4)
            titulos = ", ".join(self.fake.sentence(nb_words=3).rstrip(".") for _ in range(num_libros))
            rows.append((
                i + 1,
                self.fake.name(),
                self.fake.email(),
                titulos,
                self.fake.date_between(date(2023, 1, 1), date.today()),
                random.choice(["ACTIVO", "DEVUELTO", "VENCIDO", "activo", "devuelto"]),
            ))
        with self.pg.conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO Prestamos_Crudos (id_prestamo, nombre_usuario, correo_usuario, libros_prestados, fecha_salida, estado_prestamo) VALUES (%s, %s, %s, %s, %s, %s)",
                rows,
            )
        self.pg.conn.commit()
        log.info(f"  Prestamos_Crudos: {self.N} registros.")

    def _poblar_inventario_sedes(self):
        sedes = ["Sede Central", "Sede Norte", "Sede Sur", "Campus Virtual", "Sede Este"]
        rows = []
        for _ in range(self.N):
            rows.append((
                random.choice(sedes),
                self.fake.address().replace("\n", ", "),
                self.fake.sentence(nb_words=4).rstrip("."),
                random.randint(1, 20),
            ))
        with self.pg.conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO Inventario_Sedes (sede_nombre, ubicacion_sede, libro_asociado, cantidad_total) VALUES (%s, %s, %s, %s)",
                rows,
            )
        self.pg.conn.commit()
        log.info(f"  Inventario_Sedes: {self.N} registros.")

    def _poblar_resenias(self):
        rows = []
        for i in range(self.N):
            cal_bad = random.choice(["5", "cuatro", "3/5", "bueno", str(random.randint(1, 5))])
            rows.append((
                random.randint(1, 100),
                self.fake.sentence(nb_words=4).rstrip("."),
                self.fake.paragraph(nb_sentences=2),
                cal_bad,
            ))
        with self.pg.conn.cursor() as cur:
            cur.executemany(
                "INSERT INTO Resenias_Usuarios (usuario_id, libro_titulo, comentario, calificacion) VALUES (%s, %s, %s, %s)",
                rows,
            )
        self.pg.conn.commit()
        log.info(f"  Resenias_Usuarios: {self.N} registros.")


# ══════════════════════════════════════════════════════════════
# FASE B: VALIDACION DE CALIDAD
# ══════════════════════════════════════════════════════════════
class ValidadorCalidad:
    def __init__(self, pg: PostgreSQLManager, config_path: Path):
        self.pg      = pg
        self.config  = json.loads(config_path.read_text(encoding="utf-8"))
        self.errores = []
        self.ok      = 0

    def validar_todo(self):
        log.info("Iniciando validacion de calidad de datos...")
        self._validar_correos()
        self._validar_calificaciones()
        self._validar_estados()
        self._validar_fechas()
        self._reportar()

    def _validar_correos(self):
        rows = self.pg.ejecutar_query("SELECT id_prestamo, correo_usuario FROM Prestamos_Crudos", fetch=True)
        for r in rows:
            correo = r["correo_usuario"] or ""
            if "@" not in correo or "." not in correo.split("@")[-1]:
                self.errores.append({"tabla": "Prestamos_Crudos", "id": r["id_prestamo"], "campo": "correo_usuario", "valor": correo, "error": "Correo invalido"})
            else:
                self.ok += 1

    def _validar_calificaciones(self):
        rows = self.pg.ejecutar_query("SELECT usuario_id, calificacion FROM Resenias_Usuarios", fetch=True)
        for r in rows:
            try:
                v = int(r["calificacion"])
                if 1 <= v <= 5:
                    self.ok += 1
                else:
                    raise ValueError()
            except (ValueError, TypeError):
                self.errores.append({"tabla": "Resenias_Usuarios", "id": r["usuario_id"], "campo": "calificacion", "valor": r["calificacion"], "error": "Calificacion debe ser entero entre 1 y 5"})

    def _validar_estados(self):
        permitidos = ["ACTIVO", "DEVUELTO", "VENCIDO"]
        rows = self.pg.ejecutar_query("SELECT id_prestamo, estado_prestamo FROM Prestamos_Crudos", fetch=True)
        for r in rows:
            if (r["estado_prestamo"] or "").upper() in permitidos:
                self.ok += 1
            else:
                self.errores.append({"tabla": "Prestamos_Crudos", "id": r["id_prestamo"], "campo": "estado_prestamo", "valor": r["estado_prestamo"], "error": "Estado invalido"})

    def _validar_fechas(self):
        rows = self.pg.ejecutar_query("SELECT id_registro, fecha_publicacion FROM Biblioteca_Data", fetch=True)
        for r in rows:
            val = r["fecha_publicacion"] or ""
            try:
                anio = int(val[:4])
                if 1450 <= anio <= 2026:
                    self.ok += 1
                else:
                    raise ValueError()
            except Exception:
                self.errores.append({"tabla": "Biblioteca_Data", "id": r["id_registro"], "campo": "fecha_publicacion", "valor": val, "error": "Fecha invalida"})

    def _reportar(self):
        total = self.ok + len(self.errores)
        log.info(f"Validacion completada: {total} registros analizados.")
        log.info(f"  Correctos  : {self.ok}")
        log.info(f"  Con errores: {len(self.errores)}")
        if self.errores:
            path = LOG_DIR / f"errores_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            path.write_text(json.dumps(self.errores, indent=2, ensure_ascii=False), encoding="utf-8")
            log.info(f"Reporte de errores guardado: {path.name}")


# ══════════════════════════════════════════════════════════════
# FASE C: SEED EN TABLAS NORMALIZADAS
# ══════════════════════════════════════════════════════════════
class SeedNormalizado:
    def __init__(self, pg: PostgreSQLManager):
        self.pg   = pg
        self.fake = Faker("es_MX")

    def ejecutar(self, n=50):
        log.info(f"Ejecutando seed en tablas normalizadas ({n} registros base)...")
        cat_ids = self._seed_categorias()
        ed_ids  = self._seed_editoriales()
        aut_ids = self._seed_autores(n)
        lib_ids = self._seed_libros(n, aut_ids, cat_ids, ed_ids)
        sed_ids = self._seed_sedes()
        self._seed_inventario(sed_ids, lib_ids)
        usr_ids = self._seed_usuarios(n)
        self._seed_prestamos(n, usr_ids, lib_ids)
        self._seed_resenas(n, usr_ids, lib_ids)
        log.info("Seed normalizado completado.")

    def _seed_categorias(self):
        cats = [("Ciencia","Descubrimientos cientificos"), ("Historia","Eventos historicos"),
                ("Tecnologia","Software y sistemas"), ("Literatura","Novelas y cuentos"),
                ("Filosofia","Pensamiento critico"), ("Arte","Expresion artistica")]
        ids = []
        for nombre, desc in cats:
            row = self.pg.ejecutar_query(
                "INSERT INTO Categorias (nombre_categoria, descripcion) VALUES (%s, %s) ON CONFLICT (nombre_categoria) DO UPDATE SET nombre_categoria=EXCLUDED.nombre_categoria RETURNING id_categoria",
                (nombre, desc), fetch=True)
            ids.append(row[0]["id_categoria"])
        log.info(f"  Categorias: {len(ids)}")
        return ids

    def _seed_editoriales(self):
        eds = [("Planeta","Espana","www.planeta.es"), ("Anagrama","Espana","www.anagrama-ed.es"),
               ("Alfaguara","Colombia","www.alfaguara.com"), ("Norma","Colombia","www.norma.com")]
        ids = []
        for nombre, pais, web in eds:
            row = self.pg.ejecutar_query(
                "INSERT INTO Editoriales (nombre_editorial, pais, sitio_web) VALUES (%s, %s, %s) ON CONFLICT (nombre_editorial) DO UPDATE SET nombre_editorial=EXCLUDED.nombre_editorial RETURNING id_editorial",
                (nombre, pais, web), fetch=True)
            ids.append(row[0]["id_editorial"])
        log.info(f"  Editoriales: {len(ids)}")
        return ids

    def _seed_autores(self, n):
        ids = []
        for _ in range(n):
            row = self.pg.ejecutar_query(
                "INSERT INTO Autores (nombre, apellido, nacionalidad) VALUES (%s, %s, %s) RETURNING id_autor",
                (self.fake.first_name(), self.fake.last_name(), self.fake.country()), fetch=True)
            ids.append(row[0]["id_autor"])
        log.info(f"  Autores: {len(ids)}")
        return ids

    def _seed_libros(self, n, aut_ids, cat_ids, ed_ids):
        ids = []
        for _ in range(n):
            isbn = f"978{random.randint(1000000000,9999999999)}"
            row = self.pg.ejecutar_query(
                "INSERT INTO Libros (titulo, id_autor, id_categoria, id_editorial, fecha_publicacion, isbn) VALUES (%s,%s,%s,%s,%s,%s) RETURNING id_libro",
                (self.fake.sentence(nb_words=4).rstrip("."), random.choice(aut_ids),
                 random.choice(cat_ids), random.choice(ed_ids),
                 self.fake.date_between(date(1970,1,1), date(2024,12,31)), isbn), fetch=True)
            ids.append(row[0]["id_libro"])
        log.info(f"  Libros: {len(ids)}")
        return ids

    def _seed_sedes(self):
        sedes = [("Sede Central","Calle 50 45-23 Sabaneta"), ("Sede Norte","Carrera 43A 16-92 Medellin"), ("Sede Sur","Av Las Vegas 52-30 Envigado")]
        ids = []
        for nombre, ubic in sedes:
            row = self.pg.ejecutar_query(
                "INSERT INTO Sedes (nombre_sede, ubicacion) VALUES (%s,%s) ON CONFLICT (nombre_sede) DO UPDATE SET nombre_sede=EXCLUDED.nombre_sede RETURNING id_sede",
                (nombre, ubic), fetch=True)
            ids.append(row[0]["id_sede"])
        log.info(f"  Sedes: {len(ids)}")
        return ids

    def _seed_inventario(self, sed_ids, lib_ids):
        count = 0
        for lib_id in lib_ids:
            total = random.randint(1, 10)
            disp  = random.randint(0, total)
            try:
                self.pg.ejecutar_query(
                    "INSERT INTO Inventario (id_sede, id_libro, cantidad_total, cantidad_disponible) VALUES (%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                    (random.choice(sed_ids), lib_id, total, disp))
                count += 1
            except Exception:
                pass
        log.info(f"  Inventario: {count}")

    def _seed_usuarios(self, n):
        ids = []
        emails_usados = set()
        for _ in range(n):
            email = self.fake.email()
            while email in emails_usados:
                email = self.fake.email()
            emails_usados.add(email)
            row = self.pg.ejecutar_query(
                "INSERT INTO Usuarios (nombre, apellido, correo, telefono) VALUES (%s,%s,%s,%s) RETURNING id_usuario",
                (self.fake.first_name(), self.fake.last_name(), email, self.fake.phone_number()[:20]), fetch=True)
            ids.append(row[0]["id_usuario"])
        log.info(f"  Usuarios: {len(ids)}")
        return ids

    def _seed_prestamos(self, n, usr_ids, lib_ids):
        for _ in range(n):
            fecha_salida = self.fake.date_between(date(2024,1,1), date.today())
            fecha_venc   = fecha_salida + timedelta(days=random.randint(7,30))
            estado       = random.choice(["ACTIVO","DEVUELTO","VENCIDO"])
            fecha_real   = (fecha_venc + timedelta(days=random.randint(-5,10))) if estado == "DEVUELTO" else None
            try:
                row = self.pg.ejecutar_query(
                    "INSERT INTO Prestamos (id_usuario, fecha_salida, fecha_devolucion_esperada, fecha_devolucion_real, estado_prestamo) VALUES (%s,%s,%s,%s,%s) RETURNING id_prestamo",
                    (random.choice(usr_ids), fecha_salida, fecha_venc, fecha_real, estado), fetch=True)
                prest_id = row[0]["id_prestamo"]
                for lid in random.sample(lib_ids, min(random.randint(1,3), len(lib_ids))):
                    try:
                        self.pg.ejecutar_query(
                            "INSERT INTO Prestamo_Detalle (id_prestamo, id_libro) VALUES (%s,%s) ON CONFLICT DO NOTHING",
                            (prest_id, lid))
                    except Exception:
                        pass
            except Exception as e:
                log.debug(f"Error prestamo: {e}")
        log.info(f"  Prestamos: {n}")

    def _seed_resenas(self, n, usr_ids, lib_ids):
        count = 0
        for _ in range(n):
            try:
                self.pg.ejecutar_query(
                    "INSERT INTO Resenas (id_usuario, id_libro, comentario, calificacion) VALUES (%s,%s,%s,%s)",
                    (random.choice(usr_ids), random.choice(lib_ids), self.fake.paragraph(nb_sentences=2), random.randint(1,5)))
                count += 1
            except Exception:
                pass
        log.info(f"  Resenas: {count}")


# ══════════════════════════════════════════════════════════════
# FASE C: EJECUCION DE OBJETOS DE BD
# ══════════════════════════════════════════════════════════════
class EjecutorObjetos:
    def __init__(self, pg: PostgreSQLManager):
        self.pg = pg

    def ejecutar_auditoria(self):
        log.info("Ejecutando cursor de auditoria de prestamos...")
        try:
            with self.pg.conn.cursor() as cur:
                cur.execute("CALL sp_generar_auditoria_prestamos()")
            self.pg.conn.commit()
            log.info("Auditoria ejecutada correctamente.")
        except Exception as e:
            log.error(f"Error en auditoria: {e}")
            self.pg.conn.rollback()

    def consultar_vista_prestamos(self):
        log.info("Consultando vista vw_prestamos_activos...")
        try:
            rows = self.pg.ejecutar_query("SELECT * FROM vw_prestamos_activos LIMIT 10", fetch=True)
            log.info(f"  Prestamos activos encontrados: {len(rows)}")
            for r in rows:
                log.info(f"    {r['nombre_usuario']} | {r['libro']} | {r['estado_real']} | Retraso: {r['dias_retraso']} dias")
        except Exception as e:
            log.error(f"Error consultando vista: {e}")

    def consultar_libros_mas_prestados(self):
        log.info("Consultando vw_libros_mas_prestados...")
        try:
            rows = self.pg.ejecutar_query("SELECT * FROM vw_libros_mas_prestados LIMIT 5", fetch=True)
            for r in rows:
                log.info(f"  [{r['total_prestamos']}x] {r['titulo_libro']} - {r['nombre_autor']}")
        except Exception as e:
            log.error(f"Error consultando libros mas prestados: {e}")

    def calcular_multa(self, id_prestamo: int):
        log.info(f"Calculando multa para prestamo id={id_prestamo}...")
        try:
            rows = self.pg.ejecutar_query(f"SELECT * FROM fn_calcular_multa({id_prestamo})", fetch=True)
            if rows:
                r = rows[0]
                log.info(f"  Usuario: {r['nombre_usuario']} | Dias retraso: {r['dias_retraso']} | Multa: ${r['valor_multa']:,.0f} COP")
            else:
                log.info(f"  Prestamo {id_prestamo} sin multa o no encontrado.")
        except Exception as e:
            log.error(f"Error calculando multa: {e}")


# ══════════════════════════════════════════════════════════════
# FASE D: MIGRACION A MONGODB
# ══════════════════════════════════════════════════════════════
class MigradorMongo:
    def __init__(self, pg: PostgreSQLManager, mapping_path: Path):
        self.pg      = pg
        self.mapping = json.loads(mapping_path.read_text(encoding="utf-8"))
        self.mongo   = None
        self.mdb     = None
        self.stats   = {"migrados": 0, "errores": 0}

    def conectar(self):
        self.mongo = MongoClient(MONGO_URI, serverSelectionTimeoutMS=5000)
        self.mongo.admin.command("ping")
        self.mdb = self.mongo[MONGO_DB]
        log.info("Conexion a MongoDB exitosa.")

    def migrar(self):
        log.info("Iniciando migracion PostgreSQL a MongoDB...")
        self._migrar_usuarios()
        self._migrar_libros()
        self._migrar_prestamos()
        self._migrar_inventario()
        self._migrar_resenas()
        log.info(f"Migracion completada: {self.stats['migrados']} documentos migrados.")

    def _migrar_usuarios(self):
        col  = self.mdb["users"]
        col.drop()
        rows = self.pg.ejecutar_query("SELECT * FROM Usuarios", fetch=True)
        docs = [{"_id": r["id_usuario"], "first_name": r["nombre"], "last_name": r["apellido"],
                 "email": r["correo"], "phone": r["telefono"],
                 "registration_date": r["fecha_registro"].isoformat() if r["fecha_registro"] else None}
                for r in rows]
        if docs:
            col.insert_many(docs)
            self.stats["migrados"] += len(docs)
        log.info(f"  users: {len(docs)} documentos.")

    def _migrar_libros(self):
        col  = self.mdb["books"]
        col.drop()
        rows = self.pg.ejecutar_query(
            "SELECT l.*, a.nombre as aut_nombre, a.apellido as aut_apellido, a.nacionalidad, "
            "c.nombre_categoria, c.descripcion as cat_desc, e.nombre_editorial, e.pais, e.sitio_web "
            "FROM Libros l JOIN Autores a ON l.id_autor=a.id_autor "
            "JOIN Categorias c ON l.id_categoria=c.id_categoria "
            "LEFT JOIN Editoriales e ON l.id_editorial=e.id_editorial", fetch=True)
        docs = []
        for r in rows:
            docs.append({
                "_id": r["id_libro"], "title": r["titulo"], "isbn": r["isbn"],
                "publication_date": r["fecha_publicacion"].isoformat() if r["fecha_publicacion"] else None,
                "author": {"first_name": r["aut_nombre"], "last_name": r["aut_apellido"], "nationality": r["nacionalidad"]},
                "category": {"name": r["nombre_categoria"], "description": r["cat_desc"]},
                "publisher": {"name": r["nombre_editorial"], "country": r["pais"], "website": r["sitio_web"]} if r["nombre_editorial"] else None,
            })
        if docs:
            col.insert_many(docs)
            self.stats["migrados"] += len(docs)
        log.info(f"  books: {len(docs)} documentos.")

    def _migrar_prestamos(self):
        col      = self.mdb["loans"]
        col.drop()
        prestamos = self.pg.ejecutar_query("SELECT * FROM Prestamos", fetch=True)
        docs = []
        for p in prestamos:
            detalles = self.pg.ejecutar_query("SELECT id_libro FROM Prestamo_Detalle WHERE id_prestamo=%s", (p["id_prestamo"],), fetch=True)
            docs.append({
                "_id": p["id_prestamo"], "user_id": p["id_usuario"],
                "checkout_date": p["fecha_salida"].isoformat() if p["fecha_salida"] else None,
                "due_date": p["fecha_devolucion_esperada"].isoformat() if p["fecha_devolucion_esperada"] else None,
                "return_date": p["fecha_devolucion_real"].isoformat() if p["fecha_devolucion_real"] else None,
                "status": p["estado_prestamo"],
                "books": [d["id_libro"] for d in detalles],
            })
        if docs:
            col.insert_many(docs)
            self.stats["migrados"] += len(docs)
        log.info(f"  loans: {len(docs)} documentos.")

    def _migrar_inventario(self):
        col  = self.mdb["inventory"]
        col.drop()
        rows = self.pg.ejecutar_query(
            "SELECT i.*, s.nombre_sede, s.ubicacion FROM Inventario i JOIN Sedes s ON i.id_sede=s.id_sede", fetch=True)
        docs = [{"book_id": r["id_libro"], "branch": {"name": r["nombre_sede"], "location": r["ubicacion"]},
                 "total_copies": r["cantidad_total"], "available_copies": r["cantidad_disponible"]} for r in rows]
        if docs:
            col.insert_many(docs)
            self.stats["migrados"] += len(docs)
        log.info(f"  inventory: {len(docs)} documentos.")

    def _migrar_resenas(self):
        col  = self.mdb["reviews"]
        col.drop()
        rows = self.pg.ejecutar_query("SELECT * FROM Resenas", fetch=True)
        docs = [{"_id": r["id_resena"], "user_id": r["id_usuario"], "book_id": r["id_libro"],
                 "comment": r["comentario"], "rating": int(r["calificacion"]),
                 "review_date": r["fecha_resena"].isoformat() if r["fecha_resena"] else None} for r in rows]
        if docs:
            col.insert_many(docs)
            self.stats["migrados"] += len(docs)
        log.info(f"  reviews: {len(docs)} documentos.")

    def cerrar(self):
        if self.mongo:
            self.mongo.close()


# ══════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════
def main():
    log.info("=" * 60)
    log.info("  FRAMEWORK DE CALIDAD - BIBLIOTECA UNISABANETA")
    log.info("=" * 60)

    pg = PostgreSQLManager()
    errores = []

    try:
        pg.conectar()

        log.info("\n-- FASE A: Tablas legacy y poblamiento masivo --")
        pg.ejecutar_script(SQL_DIR / "01_script_sucio.sql")
        PobladorMasivo(pg).poblar()

        log.info("\n-- FASE B: Validacion de calidad --")
        v = ValidadorCalidad(pg, CONFIG_DIR / "config_calidad.json")
        v.validar_todo()
        errores = v.errores

        log.info("\n-- FASE C: Normalizacion y objetos de BD --")
        pg.ejecutar_script(SQL_DIR / "02_script_normalizado.sql")
        pg.ejecutar_script(SQL_DIR / "03_objetos_bd.sql")
        SeedNormalizado(pg).ejecutar(n=50)

        log.info("\n-- FASE C: Ejecucion de objetos desde Python --")
        ej = EjecutorObjetos(pg)
        ej.ejecutar_auditoria()
        ej.consultar_vista_prestamos()
        ej.consultar_libros_mas_prestados()
        ej.calcular_multa(1)

        log.info("\n-- FASE D: Migracion a MongoDB --")
        if MongoClient:
            m = MigradorMongo(pg, CONFIG_DIR / "mapping_mongo.json")
            try:
                m.conectar()
                m.migrar()
            except Exception as e:
                log.warning(f"MongoDB no disponible: {e}")
            finally:
                m.cerrar()
        else:
            log.warning("pymongo no instalado, saltando migracion.")

    except Exception as e:
        log.error(f"Error fatal: {e}")
        raise
    finally:
        pg.cerrar()

    reporte = {
        "fecha": datetime.now().isoformat(),
        "registros_con_error": len(errores),
        "errores_detalle": errores[:20],
    }
    path = LOG_DIR / f"reporte_final_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
    path.write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")
    log.info(f"\nReporte final guardado: {path.name}")
    log.info("=" * 60)
    log.info("  FRAMEWORK EJECUTADO CORRECTAMENTE")
    log.info("=" * 60)


if __name__ == "__main__":
    main()