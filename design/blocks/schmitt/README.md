# schmitt — inversor Schmitt de 6 transistores (versión 1.0)

La librería sg13g2 no tiene Schmitt. Pila p 1,04/0,13 ×2, pila n 0,76/0,13 ×2,
realimentación p/n 0,42/0,13 sobre P_MID/N_MID. Histéresis 208–310 mV en tt/ss
(V<sub>T+</sub> 0,660–0,824 V, V<sub>T−</sub> 0,414–0,557 V, 18/18); 187–311 mV con las 5 esquinas MOS.

Se usa en `comp_sup`, `comp_inf`, `wd_por` y `wd_clkmon` (2 instancias): 5 en total.

Layout: **cerrado** (29/11), 4,80 × 3,78 µm en formato de celda estándar, librería `WD_schmitt` — [docs/layout/flujo_y_lecciones.md](../../../docs/layout/flujo_y_lecciones.md).
