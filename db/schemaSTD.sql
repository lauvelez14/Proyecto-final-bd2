CREATE DATABASE IF NOT EXISTS `erp` /*!40100 DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci */ /*!80016 DEFAULT ENCRYPTION='N' */;
USE `erp`;

SET NAMES utf8mb4;
SET FOREIGN_KEY_CHECKS = 0;

-- --------------------------------------------------------
-- 1. Tabla: roles
-- --------------------------------------------------------
DROP TABLE IF EXISTS `roles`;
CREATE TABLE `roles` (
  `id_rol` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(50) NOT NULL,
  PRIMARY KEY (`id_rol`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO `roles` (`id_rol`, `nombre`) VALUES
(1, 'Administrador'),
(2, 'Vendedor'),
(3, 'Comprador')
ON DUPLICATE KEY UPDATE `nombre`=VALUES(`nombre`);

-- --------------------------------------------------------
-- 2. Tabla: usuarios
-- --------------------------------------------------------
DROP TABLE IF EXISTS `usuarios`;
CREATE TABLE `usuarios` (
  `id_usuario` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `correo` varchar(100) NOT NULL,
  `password` varchar(255) NOT NULL,
  `estado` int DEFAULT '1',
  `roles_id_rol` int NOT NULL DEFAULT '1',
  PRIMARY KEY (`id_usuario`),
  UNIQUE KEY `correo_UNIQUE` (`correo`),
  KEY `fk_usuarios_roles_idx` (`roles_id_rol`),
  CONSTRAINT `fk_usuarios_roles` FOREIGN KEY (`roles_id_rol`) REFERENCES `roles` (`id_rol`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO `usuarios` (`id_usuario`, `nombre`, `correo`, `password`, `estado`, `roles_id_rol`) VALUES
(1, 'Laura Administradora', 'admin@erp.com', 'admin123', 1, 1),
(2, 'Carlos Vendedor', 'vendedor@erp.com', 'vendedor123', 1, 2)
ON DUPLICATE KEY UPDATE `nombre`=VALUES(`nombre`);

-- --------------------------------------------------------
-- 3. Tabla: terceros (Clientes / Proveedores)
-- --------------------------------------------------------
DROP TABLE IF EXISTS `terceros`;
CREATE TABLE `terceros` (
  `id_tercero` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `correo` varchar(100) DEFAULT NULL,
  `contacto` varchar(30) NOT NULL,
  `estado` tinyint DEFAULT '1',
  PRIMARY KEY (`id_tercero`),
  UNIQUE KEY `contacto_UNIQUE` (`contacto`),
  UNIQUE KEY `correo_UNIQUE` (`correo`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO `terceros` (`id_tercero`, `nombre`, `correo`, `contacto`, `estado`) VALUES
(1, 'Distribuidora Tech SAS (Proveedor)', 'contacto@distritech.com', '3101234567', 1),
(2, 'Comercializadora Global (Proveedor)', 'ventas@global.com', '3209876543', 1),
(3, 'Juan Perez (Cliente)', 'juan.perez@email.com', '3005551234', 1),
(4, 'Soluciones Digitales SAS (Cliente)', 'compras@soluciones.com', '3154448899', 1)
ON DUPLICATE KEY UPDATE `nombre`=VALUES(`nombre`);

-- --------------------------------------------------------
-- 4. Tabla: productos
-- --------------------------------------------------------
DROP TABLE IF EXISTS `productos`;
CREATE TABLE `productos` (
  `id_producto` int NOT NULL AUTO_INCREMENT,
  `nombre` varchar(100) NOT NULL,
  `cantidad_stock` int NOT NULL DEFAULT '0',
  `nivel_minimo` int NOT NULL DEFAULT '5',
  `precioCompra` decimal(12,2) NOT NULL DEFAULT '0.00',
  `precioVenta` decimal(12,2) NOT NULL DEFAULT '0.00',
  `estado` tinyint(1) NOT NULL DEFAULT '1',
  `tarifa_iva` decimal(5,2) NOT NULL DEFAULT '0.19',
  PRIMARY KEY (`id_producto`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

INSERT INTO `productos` (`id_producto`, `nombre`, `cantidad_stock`, `nivel_minimo`, `precioCompra`, `precioVenta`, `estado`, `tarifa_iva`) VALUES
(1, 'Laptop HP ProBook 450', 15, 3, 2200000.00, 2850000.00, 1, 0.19),
(2, 'Monitor Samsung 24" FHD', 20, 5, 480000.00, 650000.00, 1, 0.19),
(3, 'Teclado Mecánico RGB', 30, 8, 110000.00, 175000.00, 1, 0.19),
(4, 'Mouse Inalámbrico Logitech', 40, 10, 45000.00, 75000.00, 1, 0.19),
(5, 'Disco SSD Kingston 1TB NVMe', 25, 5, 210000.00, 299000.00, 1, 0.19)
ON DUPLICATE KEY UPDATE `nombre`=VALUES(`nombre`);

-- --------------------------------------------------------
-- 5. Tabla: pedidos (Compras / Abastecimiento)
-- --------------------------------------------------------
DROP TABLE IF EXISTS `pedidos`;
CREATE TABLE `pedidos` (
  `id_pedido` int NOT NULL AUTO_INCREMENT,
  `fecha_pedido` timestamp NOT NULL DEFAULT CURRENT_TIMESTAMP,
  `total_pedido` decimal(12,2) DEFAULT '0.00',
  `estado_pedido` enum('Pendiente','Pagado','Anulado','Enviado','Por Pagar') DEFAULT 'Pendiente',
  `id_usuario` int NOT NULL,
  `id_tercero` int NOT NULL,
  `usuarios_id_usuario` int GENERATED ALWAYS AS (`id_usuario`) VIRTUAL,
  `tercero_id_tercero` int GENERATED ALWAYS AS (`id_tercero`) VIRTUAL,
  PRIMARY KEY (`id_pedido`),
  KEY `fk_pedidos_usuarios_idx` (`id_usuario`),
  KEY `fk_pedidos_tercero_idx` (`id_tercero`),
  CONSTRAINT `fk_pedidos_tercero` FOREIGN KEY (`id_tercero`) REFERENCES `terceros` (`id_tercero`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_pedidos_usuarios` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- --------------------------------------------------------
-- 6. Tabla: detalle_pedido
-- --------------------------------------------------------
DROP TABLE IF EXISTS `detalle_pedido`;
CREATE TABLE `detalle_pedido` (
  `id_detalle_pedido` int NOT NULL AUTO_INCREMENT,
  `id_pedido` int NOT NULL,
  `id_producto` int NOT NULL,
  `cantidad` int NOT NULL,
  `precioUnitario` decimal(12,2) NOT NULL,
  `subtotal` decimal(12,2) GENERATED ALWAYS AS ((`cantidad` * `precioUnitario`)) STORED,
  `porcentaje_iva` decimal(5,2) NOT NULL DEFAULT '0.19',
  `total_producto` decimal(12,2) GENERATED ALWAYS AS (((`cantidad` * `precioUnitario`) * (1 + `porcentaje_iva`))) STORED,
  PRIMARY KEY (`id_detalle_pedido`),
  KEY `fk_detalle_pedido__pedidos` (`id_pedido`),
  KEY `detalle_pedido_productos` (`id_producto`),
  CONSTRAINT `detalle_pedido_productos` FOREIGN KEY (`id_producto`) REFERENCES `productos` (`id_producto`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_detalle_pedido__pedidos` FOREIGN KEY (`id_pedido`) REFERENCES `pedidos` (`id_pedido`) ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- --------------------------------------------------------
-- 7. Tabla: ventas (Salidas / Clientes)
-- --------------------------------------------------------
DROP TABLE IF EXISTS `ventas`;
CREATE TABLE `ventas` (
  `id_venta` int NOT NULL AUTO_INCREMENT,
  `fecha_venta` datetime DEFAULT CURRENT_TIMESTAMP,
  `total_venta` decimal(12,2) DEFAULT '0.00',
  `estado_venta` enum('Pendiente','Pagado','Anulado','Enviado','Por Pagar') DEFAULT 'Pendiente',
  `id_usuario` int NOT NULL,
  `id_tercero` int NOT NULL,
  `usuarios_id_usuario` int GENERATED ALWAYS AS (`id_usuario`) VIRTUAL,
  `tercero_id_tercero` int GENERATED ALWAYS AS (`id_tercero`) VIRTUAL,
  PRIMARY KEY (`id_venta`),
  KEY `fk_ventas_usuarios_idx` (`id_usuario`),
  KEY `fk_ventas_tercero_idx` (`id_tercero`),
  CONSTRAINT `fk_ventas_tercero` FOREIGN KEY (`id_tercero`) REFERENCES `terceros` (`id_tercero`) ON DELETE RESTRICT ON UPDATE CASCADE,
  CONSTRAINT `fk_ventas_usuarios` FOREIGN KEY (`id_usuario`) REFERENCES `usuarios` (`id_usuario`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- --------------------------------------------------------
-- 8. Tabla: detalleventa
-- --------------------------------------------------------
DROP TABLE IF EXISTS `detalleventa`;
CREATE TABLE `detalleventa` (
  `id_detalle_venta` int NOT NULL AUTO_INCREMENT,
  `id_venta` int NOT NULL,
  `id_producto` int NOT NULL,
  `cantidad` int NOT NULL,
  `precioUnitario` decimal(12,2) NOT NULL,
  `subtotal` decimal(12,2) GENERATED ALWAYS AS ((`cantidad` * `precioUnitario`)) STORED,
  `porcentaje_iva` decimal(5,2) DEFAULT '0.19',
  `total_venta` decimal(12,2) GENERATED ALWAYS AS (((`cantidad` * `precioUnitario`) * (1 + `porcentaje_iva`))) STORED,
  PRIMARY KEY (`id_detalle_venta`),
  KEY `id_venta` (`id_venta`),
  KEY `id_producto` (`id_producto`),
  CONSTRAINT `detalleventa_ibfk_1` FOREIGN KEY (`id_venta`) REFERENCES `ventas` (`id_venta`) ON DELETE CASCADE ON UPDATE CASCADE,
  CONSTRAINT `detalleventa_ibfk_2` FOREIGN KEY (`id_producto`) REFERENCES `productos` (`id_producto`) ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

SET FOREIGN_KEY_CHECKS = 1;

-- ========================================================
-- TRIGGERS
-- ========================================================
DELIMITER ;;

-- --- DETALLE PEDIDO ---
DROP TRIGGER IF EXISTS `detalle_pedido_BEFORE_INSERT`;;
CREATE TRIGGER `detalle_pedido_BEFORE_INSERT` BEFORE INSERT ON `detalle_pedido` FOR EACH ROW
BEGIN
    DECLARE estado_prod INT;
    SELECT estado INTO estado_prod FROM productos WHERE id_producto = NEW.id_producto;
    IF estado_prod IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El producto no existe en el catálogo.';
    END IF;
    IF estado_prod = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El producto se encuentra inactivo.';
    END IF;
    IF NEW.cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cantidad menor o igual a cero, por favor ingrese un valor positivo.';
    END IF;
    IF NEW.precioUnitario < 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El precio unitario no puede ser negativo.';
    END IF;
END;;

DROP TRIGGER IF EXISTS `detalle_pedido_AFTER_INSERT`;;
CREATE TRIGGER `detalle_pedido_AFTER_INSERT` AFTER INSERT ON `detalle_pedido` FOR EACH ROW
BEGIN
    -- SUBE EL STOCK y actualiza precioCompra
    UPDATE productos
    SET cantidad_stock = cantidad_stock + NEW.cantidad,
        precioCompra = NEW.precioUnitario
    WHERE id_producto = NEW.id_producto;
    
    UPDATE pedidos
    SET total_pedido = total_pedido + ((NEW.cantidad * NEW.precioUnitario) * (1 + NEW.porcentaje_iva))
    WHERE id_pedido = NEW.id_pedido;
END;;

DROP TRIGGER IF EXISTS `detalle_pedido_BEFORE_UPDATE`;;
CREATE TRIGGER `detalle_pedido_BEFORE_UPDATE` BEFORE UPDATE ON `detalle_pedido` FOR EACH ROW
BEGIN
    DECLARE estado_actual VARCHAR(20);
    SELECT estado_pedido INTO estado_actual FROM pedidos WHERE id_pedido = NEW.id_pedido;
    IF estado_actual = 'Anulado' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Error: No se pueden modificar detalles de un pedido anulado.';
    END IF;
    IF NEW.cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cantidad menor o igual a cero, ingrese un valor positivo.';
    END IF;
    IF NEW.precioUnitario < 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El precio unitario no puede ser negativo.';
    END IF;
END;;

DROP TRIGGER IF EXISTS `detalle_pedido_AFTER_UPDATE`;;
CREATE TRIGGER `detalle_pedido_AFTER_UPDATE` AFTER UPDATE ON `detalle_pedido` FOR EACH ROW
BEGIN
    UPDATE pedidos
    SET total_pedido = total_pedido 
        - (OLD.cantidad * OLD.precioUnitario * (1 + OLD.porcentaje_iva))
        + (NEW.cantidad * NEW.precioUnitario * (1 + NEW.porcentaje_iva))
    WHERE id_pedido = NEW.id_pedido;
    
    -- Ajusta el inventario y costo según la diferencia (SUBE O BAJA EL STOCK)
    UPDATE productos
    SET cantidad_stock = (cantidad_stock - OLD.cantidad) + NEW.cantidad,
        precioCompra = NEW.precioUnitario
    WHERE id_producto = NEW.id_producto;
END;;

DROP TRIGGER IF EXISTS `detalle_pedido_AFTER_DELETE`;;
CREATE TRIGGER `detalle_pedido_AFTER_DELETE` AFTER DELETE ON `detalle_pedido` FOR EACH ROW
BEGIN
    UPDATE pedidos
    SET total_pedido = total_pedido - ((OLD.cantidad * OLD.precioUnitario) * (1 + OLD.porcentaje_iva))
    WHERE id_pedido = OLD.id_pedido;
    
    -- BAJA EL STOCK al eliminar el ítem del pedido
    UPDATE productos
    SET cantidad_stock = cantidad_stock - OLD.cantidad
    WHERE id_producto = OLD.id_producto;
END;;

-- --- PEDIDOS (CAMBIO DE ESTADO Y AJUSTE DE STOCK) ---
DROP TRIGGER IF EXISTS `pedidos_BEFORE_UPDATE`;;
CREATE TRIGGER `pedidos_BEFORE_UPDATE` BEFORE UPDATE ON `pedidos` FOR EACH ROW
BEGIN
    -- Al anular un pedido, validar que haya existencias para descontar
    IF NEW.estado_pedido = 'Anulado' AND OLD.estado_pedido <> 'Anulado' THEN
        IF EXISTS (
            SELECT 1 FROM detalle_pedido dp
            INNER JOIN productos p ON dp.id_producto = p.id_producto
            WHERE dp.id_pedido = NEW.id_pedido AND dp.cantidad > p.cantidad_stock
        ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No se puede anular el pedido: la mercancía ya fue vendida y no hay suficiente stock para descontar.';
        END IF;
    END IF;
END;;

DROP TRIGGER IF EXISTS `pedidos_AFTER_UPDATE`;;
CREATE TRIGGER `pedidos_AFTER_UPDATE` AFTER UPDATE ON `pedidos` FOR EACH ROW
BEGIN
    -- Al anular pedido -> BAJA EL STOCK
    IF NEW.estado_pedido = 'Anulado' AND OLD.estado_pedido <> 'Anulado' THEN
        UPDATE productos p
        INNER JOIN detalle_pedido dp ON p.id_producto = dp.id_producto
        SET p.cantidad_stock = p.cantidad_stock - dp.cantidad
        WHERE dp.id_pedido = NEW.id_pedido;
    END IF;

    -- Al reactivar pedido -> SUBE EL STOCK
    IF OLD.estado_pedido = 'Anulado' AND NEW.estado_pedido <> 'Anulado' THEN
        UPDATE productos p
        INNER JOIN detalle_pedido dp ON p.id_producto = dp.id_producto
        SET p.cantidad_stock = p.cantidad_stock + dp.cantidad
        WHERE dp.id_pedido = NEW.id_pedido;
    END IF;
END;;

-- --- DETALLE VENTA ---
DROP TRIGGER IF EXISTS `detalleventa_BEFORE_INSERT`;;
CREATE TRIGGER `detalleventa_BEFORE_INSERT` BEFORE INSERT ON `detalleventa` FOR EACH ROW
BEGIN
    DECLARE stock_act INT;
    DECLARE estado_prod INT;
    DECLARE costo DECIMAL(12,2);
    
    SELECT estado, cantidad_stock, precioCompra 
    INTO estado_prod, stock_act, costo 
    FROM productos 
    WHERE id_producto = NEW.id_producto;
    
    IF estado_prod IS NULL THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El producto no existe en el inventario.';
    END IF;
    IF estado_prod = 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El producto se encuentra inactivo.';
    END IF;
    IF NEW.cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Cantidad menor o igual a cero, por favor ingrese un valor positivo.';
    END IF;
    IF NEW.cantidad > stock_act THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existencias insuficientes para realizar la venta.';
    END IF;
    IF NEW.precioUnitario < costo THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El precio de venta no puede ser menor al costo de compra.';
    END IF;
END;;

DROP TRIGGER IF EXISTS `detalleventa_AFTER_INSERT`;;
CREATE TRIGGER `detalleventa_AFTER_INSERT` AFTER INSERT ON `detalleventa` FOR EACH ROW
BEGIN
    -- BAJA EL STOCK
    UPDATE productos
    SET cantidad_stock = cantidad_stock - NEW.cantidad
    WHERE id_producto = NEW.id_producto;
    
    UPDATE ventas
    SET total_venta = total_venta + ((NEW.cantidad * NEW.precioUnitario) * (1 + NEW.porcentaje_iva))
    WHERE id_venta = NEW.id_venta;
END;;

DROP TRIGGER IF EXISTS `detalleventa_BEFORE_UPDATE`;;
CREATE TRIGGER `detalleventa_BEFORE_UPDATE` BEFORE UPDATE ON `detalleventa` FOR EACH ROW
BEGIN
    DECLARE estado_actual VARCHAR(20);
    DECLARE stock_disp INT;
    DECLARE costo DECIMAL(12,2);
    
    SELECT estado_venta INTO estado_actual FROM ventas WHERE id_venta = NEW.id_venta;
    SELECT precioCompra, cantidad_stock INTO costo, stock_disp FROM productos WHERE id_producto = NEW.id_producto;
    
    IF estado_actual = 'Anulado' THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Error: No se pueden modificar detalles de una venta anulada.';
    END IF;
    IF NEW.precioUnitario < costo THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'El valor del producto no puede ser menor al costo.';
    END IF;
    IF NEW.cantidad <= 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'La cantidad debe ser mayor a cero.';
    END IF;
    IF NEW.cantidad > OLD.cantidad AND (NEW.cantidad - OLD.cantidad) > stock_disp THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Existencias insuficientes para aumentar la cantidad de la venta.';
    END IF;
END;;

DROP TRIGGER IF EXISTS `detalleventa_AFTER_UPDATE`;;
CREATE TRIGGER `detalleventa_AFTER_UPDATE` AFTER UPDATE ON `detalleventa` FOR EACH ROW
BEGIN
    UPDATE ventas
    SET total_venta = total_venta 
        - (OLD.cantidad * OLD.precioUnitario * (1 + OLD.porcentaje_iva))
        + (NEW.cantidad * NEW.precioUnitario * (1 + NEW.porcentaje_iva))
    WHERE id_venta = NEW.id_venta;
    
    -- Ajusta existencias (SUBE O BAJA EL STOCK según la diferencia)
    UPDATE productos
    SET cantidad_stock = (cantidad_stock + OLD.cantidad) - NEW.cantidad
    WHERE id_producto = NEW.id_producto;
END;;

DROP TRIGGER IF EXISTS `detalleventa_AFTER_DELETE`;;
CREATE TRIGGER `detalleventa_AFTER_DELETE` AFTER DELETE ON `detalleventa` FOR EACH ROW
BEGIN
    UPDATE ventas
    SET total_venta = total_venta - ((OLD.cantidad * OLD.precioUnitario) * (1 + OLD.porcentaje_iva))
    WHERE id_venta = OLD.id_venta;
    
    -- SUBE EL STOCK al eliminar el ítem de la venta
    UPDATE productos
    SET cantidad_stock = cantidad_stock + OLD.cantidad
    WHERE id_producto = OLD.id_producto;
END;;

-- --- VENTAS (CAMBIO DE ESTADO Y AJUSTE DE STOCK) ---
DROP TRIGGER IF EXISTS `ventas_BEFORE_UPDATE`;;
CREATE TRIGGER `ventas_BEFORE_UPDATE` BEFORE UPDATE ON `ventas` FOR EACH ROW
BEGIN
    -- Si se intenta reactivar una venta anulada, validar que haya suficiente stock
    IF OLD.estado_venta = 'Anulado' AND NEW.estado_venta <> 'Anulado' THEN
        IF EXISTS (
            SELECT 1 FROM detalleventa dv
            INNER JOIN productos p ON dv.id_producto = p.id_producto
            WHERE dv.id_venta = NEW.id_venta AND dv.cantidad > p.cantidad_stock
        ) THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'No se puede reactivar la venta: no hay suficiente stock disponible en inventario.';
        END IF;
    END IF;
END;;

DROP TRIGGER IF EXISTS `ventas_AFTER_UPDATE`;;
CREATE TRIGGER `ventas_AFTER_UPDATE` AFTER UPDATE ON `ventas` FOR EACH ROW
BEGIN
    -- Al anular venta -> SUBE EL STOCK
    IF NEW.estado_venta = 'Anulado' AND OLD.estado_venta <> 'Anulado' THEN
        UPDATE productos p
        INNER JOIN detalleventa dv ON p.id_producto = dv.id_producto
        SET p.cantidad_stock = p.cantidad_stock + dv.cantidad
        WHERE dv.id_venta = NEW.id_venta;
    END IF;

    -- Al reactivar venta -> BAJA EL STOCK
    IF OLD.estado_venta = 'Anulado' AND NEW.estado_venta <> 'Anulado' THEN
        UPDATE productos p
        INNER JOIN detalleventa dv ON p.id_producto = dv.id_producto
        SET p.cantidad_stock = p.cantidad_stock - dv.cantidad
        WHERE dv.id_venta = NEW.id_venta;
    END IF;
END;;

-- --- PRODUCTOS ---
DROP TRIGGER IF EXISTS `productos_BEFORE_UPDATE`;;
CREATE TRIGGER `productos_BEFORE_UPDATE` BEFORE UPDATE ON `productos` FOR EACH ROW
BEGIN
    IF NEW.cantidad_stock < 0 THEN
        SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Operación denegada: El stock no puede ser negativo.';
    END IF;

    IF NEW.estado = 0 AND OLD.estado = 1 THEN
        IF OLD.cantidad_stock > 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Operación denegada: El producto no se puede inactivar porque aún tiene stock.';
        END IF;
    END IF;
END;;

-- --- TERCEROS ---
DROP TRIGGER IF EXISTS `terceros_BEFORE_UPDATE`;;
CREATE TRIGGER `terceros_BEFORE_UPDATE` BEFORE UPDATE ON `terceros` FOR EACH ROW
BEGIN
    DECLARE cant_ventas INT DEFAULT 0;
    IF NEW.estado = 0 AND OLD.estado = 1 THEN
        SELECT COUNT(*) INTO cant_ventas
        FROM ventas 
        WHERE id_tercero = OLD.id_tercero;
        
        IF cant_ventas > 0 THEN
            SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT = 'Acción denegada: No se puede inactivar el tercero porque tiene ventas registradas en el sistema.';
        END IF;
    END IF;
END;;

DELIMITER ;

-- ========================================================
-- SEED DATA DE PRUEBA: Pedido inicial y Venta inicial
-- ========================================================
INSERT INTO `pedidos` (`id_pedido`, `estado_pedido`, `id_usuario`, `id_tercero`) VALUES
(1, 'Pagado', 1, 1)
ON DUPLICATE KEY UPDATE `id_pedido`=`id_pedido`;

INSERT INTO `detalle_pedido` (`id_detalle_pedido`, `id_pedido`, `id_producto`, `cantidad`, `precioUnitario`, `porcentaje_iva`) VALUES
(1, 1, 1, 5, 2200000.00, 0.19),
(2, 1, 3, 10, 110000.00, 0.19)
ON DUPLICATE KEY UPDATE `id_detalle_pedido`=`id_detalle_pedido`;

INSERT INTO `ventas` (`id_venta`, `estado_venta`, `id_usuario`, `id_tercero`) VALUES
(1, 'Pendiente', 1, 3)
ON DUPLICATE KEY UPDATE `id_venta`=`id_venta`;

INSERT INTO `detalleventa` (`id_detalle_venta`, `id_venta`, `id_producto`, `cantidad`, `precioUnitario`, `porcentaje_iva`) VALUES
(1, 1, 1, 1, 2850000.00, 0.19),
(2, 1, 3, 2, 175000.00, 0.19)
ON DUPLICATE KEY UPDATE `id_detalle_venta`=`id_detalle_venta`;
