# wd_sim: estado y decisiones

Corte: 30/11/2026.

## Estado

| Parte | Estado |
|---|---|
| Entorno Windows (Python, `.venv`, OSDI, ngspice 47, KLayout 0.30.13 portable con Ruby, kpex) | Verificado en la PC del usuario |
| Extracción kpex del oscilador | Verificada (puertos, MIM, RT y islas correctos) |
| App rediseñada como simulador (sch / PEX / LVS, estilo LTspice) | Probada en el entorno de desarrollo: 27 pruebas, incluidas corridas reales de ngspice (celda RC sin PDK) y la ventana offscreen. **Falta probarla en la PC del usuario** |
| Conversión del netlist del LVS de KLayout | Implementada, **sin probar** con un netlist real |

## Decisiones

| Tema | Decisión | Motivo |
|---|---|---|
| Alcance | Solo simular; la comparación la hace el usuario | Pedido del usuario (30/11) |
| Entradas | .sch (autodetecta el resto), netlist de xschem, GDS, netlist del LVS de KLayout | Flujo del usuario |
| PEX | Lo extrae la app con kpex 2.5D cuando falta o cambió el GDS | Ahorra un paso |
| Estímulos | Formulario por puerto, tipos de LTspice | Elegido por el usuario |
| Análisis | .tran o .dc con los campos del diálogo de LTspice | Pedido: copiar LTspice |
| Gráfico | Selector de señales y dos cursores con Δx, Δy, 1/Δx; estilo LTspice | «Markers» = cursores + selector (aclarado por el usuario) |
| Sacado | Comparación y criterios, celdas en YAML con bancos `.meas`, métricas del oscilador, línea de comandos, prueba de humo del oscilador | No hacen falta para el flujo |
| Simulador | ngspice 47 + OSDI compilados con OpenVAF (linker MSVC) | Validado en la PC del usuario |
| KLayout | Oficial con Ruby, portable en `tools\app\klayout` | El LVS de kpex es Ruby |
| Portabilidad | Rutas relativas a `tools/app` | El usuario cambia de PC |

## Pendientes

1. Probar la app en la PC: oscilador (PEX ya extraído) y schmitt.
2. «watchdoglab»: no la encontré en la carpeta conectada ni en el proyecto; falta saber dónde está para ver qué reutilizar.
3. Actualizar KLayout a 0.30.14.
4. Commit de `tools/app` (no se hizo ninguno).
