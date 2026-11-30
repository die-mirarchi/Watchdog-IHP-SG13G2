# Alcance de la tesis

Punto de partida (INFORME.html del autor, 5/10/2026): watchdog para microcontrolador en IHP SG13G2, con habilitación
EN y entrada WDI, timeout de 1 s, reset activo bajo de 100 ms, núcleo de 1,2 V e interfaces de 3,3 V, ±20 % en PVT
como objetivo.

## Cómo quedó en la versión 1.0 (16/11/2026)

- **EN eliminado** (revisión 5): el watchdog vigila desde el POR, con modo arranque de 10 s hasta el primer WDI.
  Tras un reset vuelve al modo arranque.
- **Timeout** configurable por `SET1 SET0`: 0,1 / 1 / 10 s, o deshabilitado (11).
- **Pulso de reset** de 100 ms. En el top v1.0 `RESET_OUT` es activo en alto y sin pad; la salida de drenador
  abierto activa baja queda para el anillo de pads.
- **Alimentación**: núcleo 1,2 V ±10 %. Las interfaces de 3,3 V (pads) quedan pendientes.
- **Precisión de tiempos**: −0,7…+1,4 % en MOS × T × VDD con R/C típicos, pero −21…+24 % con las esquinas de R_T y
  C_T (post-layout −21,2…+21,7 %): la especificación de tiempos es −22/+26 % sin trim, que admite el peor caso apilado (−21,9/+25,7 %).
- **Agregados**: reset de encendido propio, liberación síncrona del reset (34 flancos), configuración autorreparable
  y detector de pérdida de reloj que reinicia el watchdog.

Resumen y bloques en el [README](../README.md).
