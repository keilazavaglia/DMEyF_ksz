# Recorte 10 % de CONTINUA (binary / ranking / RF): descartado SIN correr (03/12/2026)

Plan y script fijados (`plan.md`, commits f21627c, 75bc7bb, f628339) pero **no se corrió nada**. KSZ decidió sacar
la tanda antes del "dale".

Motivo (antecedentes del resumen de experimentos de los otros grupos, sección 10, y de este auto-research):
- Ranking (lambdarank): −10,5 M en otro grupo; acá la it 60 dio −4,3 M.
- Random Forest sumado a un ensamble: empeoró (−2,4 M en otro grupo).
- Recorte fijo de CONTINUA antes de entrenar: quedarse con el 20 % dio −8,1 M y con el 30 % −1,7 M en otros grupos.
Con esos antecedentes, el costo (1 a 2 h) no se justificaba frente a lo que se esperaba aprender.

Queda el script por si se quiere retomar (los puchos disjuntos y el frenado temprano están implementados).
