# Framework de Calidad — Biblioteca UNISABANETA
**Taller: Calidad de Software | 20%**
**Autor:** Manolo Pajaro Borras
**Fecha:** Mayo 2026

---

## ¿Cómo ejecutar el proyecto?

### 1. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 2. Crear la base de datos en PostgreSQL
```sql
CREATE DATABASE biblioteca_db;
```

### 3. Configurar variables de entorno (opcional)
Copiar `.env.example` a `.env` y ajustar credenciales.

### 4. Ejecutar el orquestador
```bash
python main.py
```

---

## Estructura del proyecto

```
biblioteca_framework/
├── main.py                    # Orquestador principal
├── requirements.txt
├── sql/
│   ├── 01_script_sucio.sql    # Tablas legacy con errores intencionales
│   ├── 02_script_normalizado.sql  # Esquema en 1FN, 2FN, 3FN
│   └── 03_objetos_bd.sql      # SP, Vistas, Funciones, Cursores
├── config/
│   ├── config_calidad.json    # Reglas de validación de calidad
│   └── mapping_mongo.json     # Mapeo PostgreSQL → MongoDB
└── logs/                      # Reportes generados automáticamente
```

---

## Explicación del proceso

### Análisis del Script Legacy

El script original (`01_script_sucio.sql`) contiene cuatro tablas con los siguientes errores intencionales:

| Tabla | Error | Violación |
|---|---|---|
| `Biblioteca_Data.fecha_publicacion` | Tipo `VARCHAR` en vez de `DATE` | Tipo incorrecto |
| `Biblioteca_Data.categoria_y_descripcion` | Campo combinado en un solo TEXT | 1FN |
| `Prestamos_Crudos.libros_prestados` | Lista separada por comas | 1FN |
| `Prestamos_Crudos.id_prestamo` | `INT` sin `PRIMARY KEY` | Integridad |
| `Inventario_Sedes.libro_asociado` | `VARCHAR` sin `FOREIGN KEY` | Integridad referencial |
| `Resenias_Usuarios.calificacion` | `VARCHAR` en vez de `SMALLINT` | Tipo incorrecto |

---

### Normalización (Fase A → SQL normalizado)

Se aplicaron las tres formas normales:

**1FN — Eliminar grupos repetitivos y valores atómicos:**
- `categoria_y_descripcion` → se separó en tabla `Categorias` con `nombre_categoria` y `descripcion`.
- `libros_prestados (TEXT)` → se creó tabla `Prestamo_Detalle` que relaciona `Prestamos` con `Libros`.
- `autor_nombre` → se creó tabla `Autores` separada.

**2FN — Eliminar dependencias parciales:**
- Los datos del usuario (`nombre_usuario`, `correo_usuario`) dependían del usuario, no del préstamo → se extrajo tabla `Usuarios`.
- La información de la editorial (`editorial_info`) es independiente del libro → tabla `Editoriales`.

**3FN — Eliminar dependencias transitivas:**
- `sede_nombre` y `ubicacion_sede` eran transitivas en `Inventario_Sedes` → tabla `Sedes`.
- Datos de categoría en `Inventario_Sedes.libro_asociado` → referenciado por FK.

**Resultado:** 10 tablas normalizadas con PK y FK explícitas.

---

### Objetos de Base de Datos (Fase B)

| Objeto | Nombre | Descripción |
|---|---|---|
| SP INSERT | `sp_insertar_libro` | Inserta un libro validando FK |
| SP UPDATE | `sp_actualizar_libro` | Actualiza libro por ID |
| SP DELETE | `sp_eliminar_libro` | Elimina con validación de préstamos activos |
| SP Préstamo | `sp_registrar_prestamo` | Registra préstamo con array de libros |
| Vista | `vw_libros_mas_prestados` | Libros con más préstamos y usuarios que los solicitaron |
| Vista | `vw_prestamos_activos` | Préstamos activos con días de retraso |
| Función | `fn_calcular_multa` | Multa = días_retraso × $500 COP |
| Función | `fn_multa_total_usuario` | Suma multas de todos los préstamos de un usuario |
| Cursor (SP) | `sp_generar_auditoria_prestamos` | Recorre préstamos activos, marca vencidos, genera log |

---

### Automatización Python (main.py)

El archivo `main.py` orquesta cuatro fases:

1. **Poblamiento Masivo:** Usa `Faker` para insertar 250 registros en cada tabla sucia (1000 total), demostrando las ineficiencias del modelo sin normalizar.

2. **Validación de Calidad:** Lee `config_calidad.json` y valida:
   - Formato de correos electrónicos.
   - Calificaciones numéricas entre 1 y 5.
   - Estados de préstamo reconocidos.
   - Fechas válidas en `Biblioteca_Data`.
   Genera un JSON de errores y lo guarda en `logs/`.

3. **Seed normalizado + ejecución de objetos:**
   - Ejecuta los scripts SQL normalizados.
   - Inserta 50 registros limpios vía Python.
   - Llama al cursor de auditoría, consulta las vistas por consola, ejecuta la función de multas.

4. **Migración a MongoDB:** Lee `mapping_mongo.json` y migra las 4 tablas principales a 5 colecciones MongoDB con documentos embebidos (autor dentro de libro, sede dentro de inventario).

---

### JSON de Calidad (`config_calidad.json`)

Define:
- Tipos de datos incorrectos en el script legacy.
- Palabras clave SQL prohibidas.
- Reglas por campo: longitud mínima/máxima, formato de correo, rango de calificaciones, valores permitidos para estados.

### JSON de Mapeo (`mapping_mongo.json`)

Define cómo cada columna de PostgreSQL se transforma en un campo de MongoDB, incluyendo:
- Cambios de nombre (`titulo_libro` → `title`).
- Datos embebidos (autor, categoría, editorial dentro del documento libro).
- Conversión de tipos (`VARCHAR` → `String`, `DATE` → `Date`).
- Arrays para la relación préstamo ↔ libros.

---

## Tecnologías utilizadas

- **PostgreSQL** + `psycopg2-binary` — Base de datos relacional y conexión Python.
- **MongoDB** + `pymongo` — Base de datos documental para la migración.
- **Faker** — Generación de datos de prueba realistas.
- **Python 3.10+** — Lenguaje de automatización.
