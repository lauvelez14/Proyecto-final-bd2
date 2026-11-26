-- Ejecutar sobre la base ERP existente con un usuario administrador.
-- El script conserva ventas, pedidos, productos, usuarios y recibos existentes.
SET NAMES utf8mb4;
SET @agregar_imagen = IF(
    EXISTS (SELECT 1 FROM information_schema.COLUMNS
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'productos' AND COLUMN_NAME = 'imagen'),
    'SELECT 1',
    'ALTER TABLE productos ADD COLUMN imagen VARCHAR(255) NULL'
);
PREPARE agregar_imagen FROM @agregar_imagen;
EXECUTE agregar_imagen;
DEALLOCATE PREPARE agregar_imagen;

CREATE TABLE IF NOT EXISTS tipo_cliente (
    id int NOT NULL PRIMARY KEY
) ENGINE=InnoDB;

INSERT IGNORE INTO tipo_cliente (id)
SELECT DISTINCT tipo_cliente_id FROM tercero_tipo_cliente;

SET @ajustar_fk = IF(
    EXISTS (SELECT 1 FROM information_schema.KEY_COLUMN_USAGE
            WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'tercero_tipo_cliente'
              AND CONSTRAINT_NAME = 'fk_tipo_cliente' AND REFERENCED_TABLE_SCHEMA <> DATABASE()),
    'ALTER TABLE tercero_tipo_cliente DROP FOREIGN KEY fk_tipo_cliente, ADD CONSTRAINT fk_tipo_cliente_local FOREIGN KEY (tipo_cliente_id) REFERENCES tipo_cliente(id)',
    'SELECT 1'
);
PREPARE ajustar_fk FROM @ajustar_fk;
EXECUTE ajustar_fk;
DEALLOCATE PREPARE ajustar_fk;

CREATE TABLE IF NOT EXISTS recibos_caja (
    id_recibo int NOT NULL AUTO_INCREMENT PRIMARY KEY,
    id_venta int NOT NULL,
    fecha_recibo datetime NOT NULL DEFAULT CURRENT_TIMESTAMP,
    monto decimal(12,2) NOT NULL,
    metodo_pago enum('Efectivo','Transferencia','Tarjeta','Otro') NOT NULL DEFAULT 'Efectivo',
    observaciones varchar(255) DEFAULT NULL,
    usuarios_id_usuario int NOT NULL,
    CONSTRAINT fk_recibos_venta FOREIGN KEY (id_venta) REFERENCES ventas (id_venta),
    CONSTRAINT fk_recibos_usuario FOREIGN KEY (usuarios_id_usuario) REFERENCES usuarios (id_usuario)
) ENGINE=InnoDB;

DROP TRIGGER IF EXISTS terceros_BEFORE_UPDATE;
DROP TRIGGER IF EXISTS ventas_BEFORE_INSERT_check_tercero;
DROP TRIGGER IF EXISTS pedidos_BEFORE_INSERT_check_tercero;
DROP TRIGGER IF EXISTS detalleventa_BEFORE_INSERT;
DROP TRIGGER IF EXISTS ventas_BEFORE_UPDATE;
DROP TRIGGER IF EXISTS ventas_AFTER_UPDATE;
DROP TRIGGER IF EXISTS recibos_caja_BEFORE_INSERT;
DROP TRIGGER IF EXISTS recibos_caja_AFTER_INSERT;

DELIMITER $$

CREATE TRIGGER ventas_BEFORE_INSERT_check_tercero BEFORE INSERT ON ventas FOR EACH ROW
BEGIN
    DECLARE estado_tercero TINYINT;
    SELECT estado INTO estado_tercero FROM terceros
    WHERE id_tercero = NEW.tercero_id_tercero FOR SHARE;
    IF estado_tercero = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El cliente se encuentra inactivo.';
    END IF;
END$$

CREATE TRIGGER pedidos_BEFORE_INSERT_check_tercero BEFORE INSERT ON pedidos FOR EACH ROW
BEGIN
    DECLARE estado_tercero TINYINT;
    SELECT estado INTO estado_tercero FROM terceros
    WHERE id_tercero = NEW.tercero_id_tercero FOR SHARE;
    IF estado_tercero = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El proveedor se encuentra inactivo.';
    END IF;
END$$

CREATE TRIGGER detalleventa_BEFORE_INSERT BEFORE INSERT ON detalleventa FOR EACH ROW
BEGIN
    DECLARE stock_actual INT;
    DECLARE estado_producto INT;
    SELECT estado, cantidad_stock INTO estado_producto, stock_actual
    FROM productos WHERE id_producto = NEW.id_producto FOR UPDATE;
    IF estado_producto = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El producto se encuentra inactivo.';
    END IF;
    IF NEW.cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La cantidad debe ser mayor a cero.';
    END IF;
    IF NEW.cantidad > stock_actual THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Stock insuficiente para realizar la venta.';
    END IF;
END$$

CREATE TRIGGER ventas_BEFORE_UPDATE BEFORE UPDATE ON ventas FOR EACH ROW
BEGIN
    IF OLD.estado_venta = 'Anulado' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Una venta anulada no puede volver a modificarse.';
    END IF;
    IF OLD.estado_venta = 'Por Pagar' AND NEW.estado_venta NOT IN ('Por Pagar', 'Anulado')
        AND (NEW.estado_venta <> 'Pagado' OR OLD.total_venta <= 0
             OR OLD.total_venta <> (SELECT COALESCE(SUM(monto), 0)
                                    FROM recibos_caja WHERE id_venta = OLD.id_venta)) THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La factura a cr?dito conserva su saldo pendiente.';
    END IF;
END$$

CREATE TRIGGER ventas_AFTER_UPDATE AFTER UPDATE ON ventas FOR EACH ROW
BEGIN
    IF NEW.estado_venta = 'Anulado' THEN
        UPDATE productos p
        INNER JOIN (
            SELECT id_producto, SUM(cantidad) AS cantidad
            FROM detalleventa WHERE id_venta = NEW.id_venta GROUP BY id_producto
        ) dv ON p.id_producto = dv.id_producto
        SET p.cantidad_stock = p.cantidad_stock + dv.cantidad;
    END IF;
END$$

CREATE TRIGGER recibos_caja_BEFORE_INSERT BEFORE INSERT ON recibos_caja FOR EACH ROW
BEGIN
    DECLARE estado_factura VARCHAR(20);
    DECLARE total_factura DECIMAL(12,2);
    DECLARE total_abonado DECIMAL(12,2);
    IF NEW.monto <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El monto del abono debe ser mayor a cero.';
    END IF;
    SELECT estado_venta, total_venta INTO estado_factura, total_factura
    FROM ventas WHERE id_venta = NEW.id_venta FOR UPDATE;
    IF NOT (estado_factura <=> 'Por Pagar') THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El abono requiere una factura en estado Por Pagar.';
    END IF;
    SELECT COALESCE(SUM(monto), 0) INTO total_abonado
    FROM recibos_caja WHERE id_venta = NEW.id_venta FOR SHARE;
    IF total_abonado + NEW.monto > total_factura THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El monto del abono excede el saldo pendiente de la factura.';
    END IF;
END$$

CREATE TRIGGER recibos_caja_AFTER_INSERT AFTER INSERT ON recibos_caja FOR EACH ROW
BEGIN
    UPDATE ventas
    SET estado_venta = 'Pagado'
    WHERE id_venta = NEW.id_venta AND estado_venta = 'Por Pagar'
        AND total_venta = (SELECT SUM(monto) FROM recibos_caja WHERE id_venta = NEW.id_venta);
END$$

DELIMITER ;
