-- ============================================================
-- OBJETOS DE BASE DE DATOS: SP, VISTAS, FUNCIONES, CURSORES
-- Fase B del Framework de Calidad
-- Autor: Manolo Pajaro Borras - UNISABANETA
-- ============================================================


-- ============================================================
-- STORED PROCEDURES: CRUD para tabla Libros
-- ============================================================

-- SP: Insertar Libro
CREATE OR REPLACE PROCEDURE sp_insertar_libro(
    p_titulo VARCHAR(255),
    p_id_autor INT,
    p_id_categoria INT,
    p_id_editorial INT,
    p_fecha_publicacion DATE,
    p_isbn VARCHAR(20)
)
LANGUAGE plpgsql AS $$
BEGIN
    INSERT INTO Libros (titulo, id_autor, id_categoria, id_editorial, fecha_publicacion, isbn)
    VALUES (p_titulo, p_id_autor, p_id_categoria, p_id_editorial, p_fecha_publicacion, p_isbn);
    RAISE NOTICE 'Libro "%" insertado correctamente.', p_titulo;
EXCEPTION
    WHEN unique_violation THEN
        RAISE EXCEPTION 'El ISBN % ya existe en la base de datos.', p_isbn;
    WHEN foreign_key_violation THEN
        RAISE EXCEPTION 'Error de clave foranea: verifique autor, categoria o editorial.';
END;
$$;

-- SP: Actualizar Libro
CREATE OR REPLACE PROCEDURE sp_actualizar_libro(
    p_id_libro INT,
    p_titulo VARCHAR(255),
    p_id_autor INT,
    p_id_categoria INT,
    p_id_editorial INT,
    p_fecha_publicacion DATE
)
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Libros WHERE id_libro = p_id_libro) THEN
        RAISE EXCEPTION 'No existe un libro con id %.', p_id_libro;
    END IF;
    UPDATE Libros
    SET titulo = p_titulo,
        id_autor = p_id_autor,
        id_categoria = p_id_categoria,
        id_editorial = p_id_editorial,
        fecha_publicacion = p_fecha_publicacion
    WHERE id_libro = p_id_libro;
    RAISE NOTICE 'Libro id % actualizado correctamente.', p_id_libro;
END;
$$;

-- SP: Eliminar Libro
CREATE OR REPLACE PROCEDURE sp_eliminar_libro(
    p_id_libro INT
)
LANGUAGE plpgsql AS $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Libros WHERE id_libro = p_id_libro) THEN
        RAISE EXCEPTION 'No existe un libro con id %.', p_id_libro;
    END IF;
    IF EXISTS (
        SELECT 1 FROM Prestamo_Detalle pd
        JOIN Prestamos p ON pd.id_prestamo = p.id_prestamo
        WHERE pd.id_libro = p_id_libro AND p.estado_prestamo = 'ACTIVO'
    ) THEN
        RAISE EXCEPTION 'No se puede eliminar el libro id % porque tiene prestamos activos.', p_id_libro;
    END IF;
    DELETE FROM Libros WHERE id_libro = p_id_libro;
    RAISE NOTICE 'Libro id % eliminado correctamente.', p_id_libro;
END;
$$;

-- SP: Registrar Prestamo completo
CREATE OR REPLACE PROCEDURE sp_registrar_prestamo(
    p_id_usuario INT,
    p_ids_libros INT[],
    p_dias_prestamo INT DEFAULT 15
)
LANGUAGE plpgsql AS $$
DECLARE
    v_id_prestamo INT;
    v_id_libro INT;
BEGIN
    IF NOT EXISTS (SELECT 1 FROM Usuarios WHERE id_usuario = p_id_usuario) THEN
        RAISE EXCEPTION 'Usuario id % no existe.', p_id_usuario;
    END IF;

    INSERT INTO Prestamos (id_usuario, fecha_salida, fecha_devolucion_esperada, estado_prestamo)
    VALUES (p_id_usuario, CURRENT_DATE, CURRENT_DATE + p_dias_prestamo, 'ACTIVO')
    RETURNING id_prestamo INTO v_id_prestamo;

    FOREACH v_id_libro IN ARRAY p_ids_libros LOOP
        IF NOT EXISTS (SELECT 1 FROM Libros WHERE id_libro = v_id_libro) THEN
            RAISE EXCEPTION 'El libro id % no existe.', v_id_libro;
        END IF;
        INSERT INTO Prestamo_Detalle (id_prestamo, id_libro) VALUES (v_id_prestamo, v_id_libro);
    END LOOP;

    RAISE NOTICE 'Prestamo id % registrado para usuario id % con % libro(s).',
        v_id_prestamo, p_id_usuario, array_length(p_ids_libros, 1);
END;
$$;


-- ============================================================
-- VISTA: Libros mas prestados con nombres de usuarios
-- ============================================================
CREATE OR REPLACE VIEW vw_libros_mas_prestados AS
SELECT
    l.id_libro,
    l.titulo AS titulo_libro,
    CONCAT(a.nombre, ' ', a.apellido) AS nombre_autor,
    c.nombre_categoria,
    COUNT(pd.id_detalle) AS total_prestamos,
    STRING_AGG(DISTINCT CONCAT(u.nombre, ' ', u.apellido), ', ') AS usuarios_que_prestaron
FROM Libros l
JOIN Autores a ON l.id_autor = a.id_autor
JOIN Categorias c ON l.id_categoria = c.id_categoria
JOIN Prestamo_Detalle pd ON l.id_libro = pd.id_libro
JOIN Prestamos p ON pd.id_prestamo = p.id_prestamo
JOIN Usuarios u ON p.id_usuario = u.id_usuario
GROUP BY l.id_libro, l.titulo, a.nombre, a.apellido, c.nombre_categoria
ORDER BY total_prestamos DESC;

-- VISTA: Prestamos activos con detalle completo
CREATE OR REPLACE VIEW vw_prestamos_activos AS
SELECT
    p.id_prestamo,
    CONCAT(u.nombre, ' ', u.apellido) AS nombre_usuario,
    u.correo,
    l.titulo AS libro,
    p.fecha_salida,
    p.fecha_devolucion_esperada,
    CASE
        WHEN p.fecha_devolucion_esperada < CURRENT_DATE THEN 'VENCIDO'
        ELSE 'VIGENTE'
    END AS estado_real,
    (CURRENT_DATE - p.fecha_devolucion_esperada) AS dias_retraso
FROM Prestamos p
JOIN Usuarios u ON p.id_usuario = u.id_usuario
JOIN Prestamo_Detalle pd ON p.id_prestamo = pd.id_prestamo
JOIN Libros l ON pd.id_libro = l.id_libro
WHERE p.estado_prestamo = 'ACTIVO';


-- ============================================================
-- FUNCION: Calcular multa por retraso ($500 COP por dia)
-- ============================================================
CREATE OR REPLACE FUNCTION fn_calcular_multa(
    p_id_prestamo INT,
    p_valor_dia_multa NUMERIC DEFAULT 500.00
)
RETURNS TABLE(
    id_prestamo INT,
    nombre_usuario TEXT,
    dias_retraso INT,
    valor_multa NUMERIC
)
LANGUAGE plpgsql AS $$
BEGIN
    RETURN QUERY
    SELECT
        p.id_prestamo,
        CONCAT(u.nombre, ' ', u.apellido)::TEXT AS nombre_usuario,
        GREATEST(0, (CURRENT_DATE - p.fecha_devolucion_esperada))::INT AS dias_retraso,
        GREATEST(0, (CURRENT_DATE - p.fecha_devolucion_esperada) * p_valor_dia_multa)::NUMERIC AS valor_multa
    FROM Prestamos p
    JOIN Usuarios u ON p.id_usuario = u.id_usuario
    WHERE p.id_prestamo = p_id_prestamo
      AND p.estado_prestamo = 'ACTIVO';
END;
$$;

CREATE OR REPLACE FUNCTION fn_multa_total_usuario(p_id_usuario INT)
RETURNS NUMERIC
LANGUAGE plpgsql AS $$
DECLARE
    v_total NUMERIC := 0;
    v_multa NUMERIC;
    v_id_prestamo INT;
BEGIN
    FOR v_id_prestamo IN
        SELECT id_prestamo FROM Prestamos
        WHERE id_usuario = p_id_usuario AND estado_prestamo = 'ACTIVO'
          AND fecha_devolucion_esperada < CURRENT_DATE
    LOOP
        SELECT valor_multa INTO v_multa FROM fn_calcular_multa(v_id_prestamo);
        v_total := v_total + COALESCE(v_multa, 0);
    END LOOP;
    RETURN v_total;
END;
$$;


-- ============================================================
-- CURSOR: Recorrer prestamos activos y generar auditoria
-- ============================================================
CREATE OR REPLACE PROCEDURE sp_generar_auditoria_prestamos()
LANGUAGE plpgsql AS $$
DECLARE
    cur_prestamos CURSOR FOR
        SELECT
            p.id_prestamo,
            p.id_usuario,
            p.fecha_salida,
            p.fecha_devolucion_esperada,
            p.estado_prestamo,
            CURRENT_DATE - p.fecha_devolucion_esperada AS dias_retraso
        FROM Prestamos p
        WHERE p.estado_prestamo = 'ACTIVO';

    v_registro RECORD;
    v_descripcion TEXT;
    v_accion VARCHAR(50);
    v_contador INT := 0;
BEGIN
    OPEN cur_prestamos;

    LOOP
        FETCH cur_prestamos INTO v_registro;
        EXIT WHEN NOT FOUND;

        IF v_registro.dias_retraso > 0 THEN
            v_accion := 'ALERTA_VENCIMIENTO';
            v_descripcion := FORMAT(
                'Prestamo %s del usuario %s lleva %s dias de retraso. Multa estimada: $%s COP',
                v_registro.id_prestamo,
                v_registro.id_usuario,
                v_registro.dias_retraso,
                v_registro.dias_retraso * 500
            );
            UPDATE Prestamos SET estado_prestamo = 'VENCIDO'
            WHERE id_prestamo = v_registro.id_prestamo;
        ELSE
            v_accion := 'PRESTAMO_VIGENTE';
            v_descripcion := FORMAT(
                'Prestamo %s del usuario %s esta vigente. Vence: %s',
                v_registro.id_prestamo,
                v_registro.id_usuario,
                v_registro.fecha_devolucion_esperada
            );
        END IF;

        INSERT INTO Auditoria_Prestamos (id_prestamo, id_usuario, accion, descripcion)
        VALUES (v_registro.id_prestamo, v_registro.id_usuario, v_accion, v_descripcion);

        v_contador := v_contador + 1;
    END LOOP;

    CLOSE cur_prestamos;

    RAISE NOTICE 'Auditoria completada. % registros procesados.', v_contador;
END;
$$;
