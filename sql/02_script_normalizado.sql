-- ============================================================
-- SCRIPT NORMALIZADO: GESTIÓN DE BIBLIOTECA
-- Aplicando 1FN, 2FN y 3FN
-- Autor: Manolo Pajaro Borras - UNISABANETA
-- Fecha: 2026
-- ============================================================

-- Eliminar tablas antiguas si existen
DROP TABLE IF EXISTS Auditoria_Prestamos CASCADE;
DROP TABLE IF EXISTS Resenas CASCADE;
DROP TABLE IF EXISTS Prestamo_Detalle CASCADE;
DROP TABLE IF EXISTS Prestamos CASCADE;
DROP TABLE IF EXISTS Inventario CASCADE;
DROP TABLE IF EXISTS Sedes CASCADE;
DROP TABLE IF EXISTS Libros CASCADE;
DROP TABLE IF EXISTS Autores CASCADE;
DROP TABLE IF EXISTS Editoriales CASCADE;
DROP TABLE IF EXISTS Categorias CASCADE;
DROP TABLE IF EXISTS Usuarios CASCADE;

-- ============================================================
-- TABLA: Categorias (extraída de categoria_y_descripcion - 1FN)
-- ============================================================
CREATE TABLE Categorias (
    id_categoria SERIAL PRIMARY KEY,
    nombre_categoria VARCHAR(100) NOT NULL UNIQUE,
    descripcion TEXT
);

-- ============================================================
-- TABLA: Editoriales (extraída de editorial_info - 3FN)
-- ============================================================
CREATE TABLE Editoriales (
    id_editorial SERIAL PRIMARY KEY,
    nombre_editorial VARCHAR(255) NOT NULL UNIQUE,
    pais VARCHAR(100),
    sitio_web VARCHAR(255)
);

-- ============================================================
-- TABLA: Autores (extraída de autor_nombre - 1FN / 2FN)
-- ============================================================
CREATE TABLE Autores (
    id_autor SERIAL PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    apellido VARCHAR(150) NOT NULL,
    nacionalidad VARCHAR(100)
);

-- ============================================================
-- TABLA: Libros (normalizada desde Biblioteca_Data)
-- ============================================================
CREATE TABLE Libros (
    id_libro SERIAL PRIMARY KEY,
    titulo VARCHAR(255) NOT NULL,
    id_autor INT NOT NULL,
    id_categoria INT NOT NULL,
    id_editorial INT,
    fecha_publicacion DATE,              -- Corregido: DATE en lugar de VARCHAR
    isbn VARCHAR(20) UNIQUE,
    CONSTRAINT fk_libro_autor FOREIGN KEY (id_autor) REFERENCES Autores(id_autor),
    CONSTRAINT fk_libro_categoria FOREIGN KEY (id_categoria) REFERENCES Categorias(id_categoria),
    CONSTRAINT fk_libro_editorial FOREIGN KEY (id_editorial) REFERENCES Editoriales(id_editorial)
);

-- ============================================================
-- TABLA: Usuarios (extraída de Prestamos_Crudos - 2FN)
-- ============================================================
CREATE TABLE Usuarios (
    id_usuario SERIAL PRIMARY KEY,
    nombre VARCHAR(150) NOT NULL,
    apellido VARCHAR(150) NOT NULL,
    correo VARCHAR(255) NOT NULL UNIQUE,
    telefono VARCHAR(20),
    fecha_registro DATE DEFAULT CURRENT_DATE
);

-- ============================================================
-- TABLA: Prestamos (normalizada desde Prestamos_Crudos)
-- ============================================================
CREATE TABLE Prestamos (
    id_prestamo SERIAL PRIMARY KEY,
    id_usuario INT NOT NULL,
    fecha_salida DATE NOT NULL DEFAULT CURRENT_DATE,
    fecha_devolucion_esperada DATE NOT NULL,
    fecha_devolucion_real DATE,
    estado_prestamo VARCHAR(20) NOT NULL DEFAULT 'ACTIVO'
        CHECK (estado_prestamo IN ('ACTIVO', 'DEVUELTO', 'VENCIDO')),
    CONSTRAINT fk_prestamo_usuario FOREIGN KEY (id_usuario) REFERENCES Usuarios(id_usuario)
);

-- ============================================================
-- TABLA: Prestamo_Detalle (resuelve libros_prestados TEXT - 1FN)
-- Relación muchos a muchos entre Prestamos y Libros
-- ============================================================
CREATE TABLE Prestamo_Detalle (
    id_detalle SERIAL PRIMARY KEY,
    id_prestamo INT NOT NULL,
    id_libro INT NOT NULL,
    CONSTRAINT fk_detalle_prestamo FOREIGN KEY (id_prestamo) REFERENCES Prestamos(id_prestamo),
    CONSTRAINT fk_detalle_libro FOREIGN KEY (id_libro) REFERENCES Libros(id_libro),
    CONSTRAINT uq_prestamo_libro UNIQUE (id_prestamo, id_libro)
);

-- ============================================================
-- TABLA: Sedes
-- ============================================================
CREATE TABLE Sedes (
    id_sede SERIAL PRIMARY KEY,
    nombre_sede VARCHAR(100) NOT NULL UNIQUE,
    ubicacion VARCHAR(255) NOT NULL
);

-- ============================================================
-- TABLA: Inventario (normalizada desde Inventario_Sedes - 3FN)
-- ============================================================
CREATE TABLE Inventario (
    id_inventario SERIAL PRIMARY KEY,
    id_sede INT NOT NULL,
    id_libro INT NOT NULL,
    cantidad_total INT NOT NULL DEFAULT 0 CHECK (cantidad_total >= 0),
    cantidad_disponible INT NOT NULL DEFAULT 0 CHECK (cantidad_disponible >= 0),
    CONSTRAINT fk_inv_sede FOREIGN KEY (id_sede) REFERENCES Sedes(id_sede),
    CONSTRAINT fk_inv_libro FOREIGN KEY (id_libro) REFERENCES Libros(id_libro),
    CONSTRAINT uq_sede_libro UNIQUE (id_sede, id_libro)
);

-- ============================================================
-- TABLA: Resenas (normalizada desde Resenias_Usuarios)
-- ============================================================
CREATE TABLE Resenas (
    id_resena SERIAL PRIMARY KEY,
    id_usuario INT NOT NULL,
    id_libro INT NOT NULL,
    comentario TEXT,
    calificacion SMALLINT NOT NULL CHECK (calificacion BETWEEN 1 AND 5),  -- Corregido: numérico
    fecha_resena DATE DEFAULT CURRENT_DATE,
    CONSTRAINT fk_resena_usuario FOREIGN KEY (id_usuario) REFERENCES Usuarios(id_usuario),
    CONSTRAINT fk_resena_libro FOREIGN KEY (id_libro) REFERENCES Libros(id_libro)
);

-- ============================================================
-- TABLA: Auditoria_Prestamos (para el cursor de auditoría)
-- ============================================================
CREATE TABLE Auditoria_Prestamos (
    id_auditoria SERIAL PRIMARY KEY,
    id_prestamo INT NOT NULL,
    id_usuario INT NOT NULL,
    accion VARCHAR(50) NOT NULL,
    descripcion TEXT,
    fecha_auditoria TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
