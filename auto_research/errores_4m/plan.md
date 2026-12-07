# Análisis de errores del modelo 4m (julio a septiembre 2019, lista de 4.100): plan fijado ANTES de correr

Fecha: 07/12/2026. Pedido de KSZ ("sí" a la propuesta: mirar las bajas que no detectamos y los CONTINUA que quedan
en la lista). **Exploratorio:** no decide nada ni va al pipeline. Lo que salga son ideas de variables para probar
después con el juez de siempre.

## Los cuatro grupos

Con las predicciones fuera de muestra guardadas del juez (modelo 4m, promedio de 10 semillas), en cada mes se
arma la lista de los 4.100 clientes con más probabilidad:

| Grupo | Qué es | En la plata |
| --- | --- | --- |
| **TP**, bajas atrapadas | BAJA+2 dentro de la lista | +1.072.500 cada una |
| **FN**, bajas perdidas | BAJA+2 fuera de la lista | lo que se deja de ganar |
| **FP**, falsas alarmas | CONTINUA dentro de la lista | −27.500 cada una |
| **TN** | CONTINUA fuera de la lista | nada (muestra de 20.000 por mes) |

Las BAJA+1 dentro de la lista se cuentan aparte: el modelo las entrena como positivas, así que "acierta" con
ellas, aunque no suman plata.

## Qué se mide

**Parte 1, FP contra TP** (lo más útil): los dos grupos están arriba, con probabilidades parecidas. Para cada una
de las 602 variables del 4m (originales, lags y deltas, con R1), su **AUC sola** para separar FP de TP: 0,5 = no
separa, 1 (o 0) = separa perfecto. Si una variable separa bien a estos dos grupos, es información que el modelo
**no está usando** en el borde de la lista, donde se gana o se pierde la plata.

**Parte 2, FN contra TN y FN contra TP**: lo mismo, para describir a las bajas perdidas. Más un **modelo chico**
(LightGBM de 200 árboles con 15 hojas, validación cruzada de 5 partes) que intenta separar FN de TN. Se compara su
AUC con el del puntaje del 4m dentro de esos mismos dos grupos:
- si el modelo chico apenas supera al puntaje del 4m, las bajas perdidas son "invisibles" con estos datos;
- si lo supera por mucho, hay un patrón que el modelo general no usa, y miramos qué variables usa el chico.
Lo mismo para FP contra TP.

## Criterios fijados antes

- Una variable **"separa"** si su AUC con los 3 meses juntos es ≥ 0,60 (o ≤ 0,40) **y** en cada mes da ≥ 0,55 (o ≤ 0,45)
  en la misma dirección. Pedir los 3 meses evita quedarse con casualidades de un mes.
- Modelo chico: **"hay patrón"** si su AUC supera al del puntaje del 4m en ≥ 0,05 dentro de los mismos dos grupos.
  Si no, "no hay patrón que agregar".
- **Hipótesis previa:** las FN se parecen a los CONTINUA (clientes activos que se van sin aviso: \~1/3 de las bajas no
  son predecibles con los datos del mes, análisis de errores del 1/12). Entre FP y TP espero pocas variables que
  separen, porque el modelo ya las puso a todas arriba usando esa información.

## Limitaciones y autocrítica

- **Se elige el grupo mirando la respuesta:** un modelo entrenado para separar FN de TN no sirve para producción,
  porque en un mes nuevo no se sabe quién es FN. Es lo mismo que pasó con el "especialista" del 1/12, que no
  mejoró. Por eso aquí solo se describe, y cualquier idea vuelve al juez.
- **AUC de una variable sola:** que una variable separe FP de TP no garantiza que sume al modelo. Puede estar
  correlacionada con otras, o el modelo puede ya usarla en otras ramas. Es una pista, no una prueba.
- **Grupos chicos:** \~400–500 TP y \~150–250 FN por mes; con 3 meses juntos alcanza para un AUC con error \~±0,02 a 0,03.
- **Los meses del juez:** julio, agosto y septiembre ya se usaron muchas veces. Una variable que salga de acá y
  después gane en esos mismos meses está algo favorecida. Lo ideal es confirmarla también en las bajas de los
  meses de train (201903–06), como se hizo con el ticket de débitos.
- Octubre 2019 no se lee.

## Alternativas consideradas

- **SHAP por cliente** (por qué el modelo puso a cada FP arriba): más fino, pero la librería no está instalada y no
  responde "qué falta", solo "qué usó".
- **Mirar a mano 20 casos de cada grupo**: útil para entender, pero no generaliza. Se puede hacer después, sobre
  las variables que salgan.
- **Re-entrenar sacando a las BAJA+1 de positivas**: ya probado y perdió 9 a 12 M.

## Tiempo estimado

\~3 a 5 minutos (arma las 602 variables de 3 meses, compara y entrena 10 modelos chicos). Corre Claude, después de la
prueba del ticket de débitos, sin nada en paralelo.
