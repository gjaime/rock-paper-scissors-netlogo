# Piedra, papel o tijera — NetLogo

[English — versión principal](README.md)

Modelo reproducible de poblaciones en 2D para **NetLogo 7.0.4**, con dos distribuciones iniciales, dos modos de movimiento y dos reglas de interacción. Inicia con 200 agentes por especie en un universo periódico de 100 × 100 parches. La interfaz y el código están en inglés; Info también contiene instrucciones en español.

**Modelos extendidos: 5 y 15 especies**

Los tres modelos forman parte de este repositorio. Las variantes extendidas comparten el motor de agentes `models/cyclic-competition.nls` y las reglas de `models/rulesets.nls`:

| Abrir en NetLogo | Agentes por especie | Total inicial | Universo periódico predeterminado | Rectángulo lleno por especie |
| --- | ---: | ---: | --- | --- |
| `rock-paper-scissors.nlogox` | 200 | 600 | 100 × 100 | 10 × 20, Y interior |
| `rock-paper-scissors-lizard-spock.nlogox` | **150** | **750** | **159 × 159** | **10 × 15**, anillo interior |
| `rock-paper-scissors-15.nlogox` | **100** | **1,500** | **295 × 295** | **10 × 10**, anillo interior |

RPSLS fue creado por [Sam Kass y Karen Bryla](https://www.samkass.com/theories/RPSSL.html) y popularizado por *The Big Bang Theory*. Piedra vence a tijera y lagarto; tijera vence a papel y lagarto; papel vence a piedra y Spock; lagarto vence a papel y Spock; Spock vence a piedra y tijera. La [variante de 15 especies es de David C. Lovelace](https://www.umop.com/rps15.htm).

Ambas reglas se representan mediante una secuencia circular: cada especie vence a las siguientes `(n − 1) / 2`, continuando desde el principio al llegar al final. Los órdenes utilizados son:

- **5:** rock, scissors, lizard, paper, Spock. Cada especie gana dos encuentros distintos y pierde otros dos.
- **15:** rock, fire, scissors, snake, human, tree, wolf, sponge, paper, air, water, dragon, devil, lightning, gun. Cada especie vence a siete y pierde ante siete.

En las variantes extendidas, `agents-per-species` controla la población inicial de cada especie. `initial-layout` selecciona `rectangular-clusters` o `random`; `kill-?` selecciona aniquilación o conversión. Los centros quedan a intervalos angulares iguales sobre un círculo de radio 35% del lado del mundo. El tamaño automático busca una ocupación global máxima de 3% y después aumenta hasta que **cada par de rectángulos esté separado al menos `min-cluster-gap` (30 por defecto), incluyendo las fronteras periódicas**. Las distancias mínimas entre centros de parches ocupados son 45 y aproximadamente 30.48. La distribución aleatoria utiliza parches iniciales distintos en todo el universo; los tamaños automáticos respectivos son 159 × 159 y 224 × 224. La ventana de observación conserva 750 × 750 píxeles.

Setup congela la semilla, poblaciones, reglas, distribución y controles de movimiento. **New seed and setup** utiliza una nueva semilla; **Save run CSV** guarda todas las poblaciones, contadores y configuración inicial en `runs/`, con timestamp y sufijo `rpsls` o `rps15`. La configuración incluye las reglas de dominancia, colores, figuras, límites de los clusters, densidad y separación mínima medida. Conserva `models/` junto a los archivos del modelo.

Con más de tres especies, **la primera extinción no determina en general al ganador final**. Solo se infiere un ganador definitivo cuando una especie superviviente vence a todas las demás; en otro caso el resultado sigue sin resolver. Se registran todas las primeras extinciones si coinciden en el mismo paso. La corrida interactiva termina al quedar una especie o alcanzar `max-steps` (60,000 por defecto); `go-for-horizon` continúa hasta el límite exacto y `go-for-outcome` permite detenerse cuando el ganador ya se puede deducir.

Los datos extendidos tienen un analizador que reconoce todas sus especies:

```sh
.venv/bin/python -m analysis.analyze_cyclic_run runs/RUN-ID-rps15-populations.csv \
  --output runs/analysis/rps15-example
```

Valida la trayectoria contra la configuración guardada y genera curvas de población, un mapa de fracciones por especie y un resumen JSON con primeras extinciones, fundamento del ganador y diversidad final. `scripts.run_batch` y las herramientas de ajustes/oscilaciones de tres especies descritas abajo siguen dirigidos al modelo clásico.

**Diagramas de dominancia de las variantes extendidas**

Las flechas van del **ganador al perdedor** y su etiqueta indica la relación: por ejemplo, piedra «aplasta» a tijera y lagarto «envenena» a Spock. Dos agentes de la misma especie empatan.

**5 especies — 10 enfrentamientos distintos**

```mermaid
flowchart LR
    rock["Piedra"]
    scissors["Tijera"]
    lizard["Lagarto"]
    paper["Papel"]
    spock["Spock"]
    rock -->|"aplasta"| scissors
    rock -->|"aplasta"| lizard
    scissors -->|"decapita"| lizard
    scissors -->|"corta"| paper
    lizard -->|"come"| paper
    lizard -->|"envenena"| spock
    paper -->|"refuta"| spock
    paper -->|"cubre"| rock
    spock -->|"vaporiza"| rock
    spock -->|"destroza"| scissors
    style rock fill:#fed7aa,stroke:#334155,color:#111827
    style paper fill:#bae6fd,stroke:#334155,color:#111827
    style scissors fill:#fbcfe8,stroke:#334155,color:#111827
```

<details>
<summary>15 especies — grafo completo de los 105 enfrentamientos</summary>

Cada nodo tiene siete flechas salientes (victorias) y siete entrantes (derrotas). El orden circular descrito arriba comprime estas mismas 105 relaciones. Las etiquetas resumen las [relaciones de RPS-15 descritas por David C. Lovelace](https://www.umop.com/rps15.htm), traducidas al español.

```mermaid
flowchart LR
    rock["Piedra"]
    fire["Fuego"]
    scissors["Tijera"]
    snake["Serpiente"]
    human["Humano"]
    tree["Árbol"]
    wolf["Lobo"]
    sponge["Esponja"]
    paper["Papel"]
    air["Aire"]
    water["Agua"]
    dragon["Dragón"]
    devil["Diablo"]
    lightning["Rayo"]
    gun["Pistola"]
    rock -->|"apaga"| fire
    rock -->|"aplasta"| scissors
    rock -->|"aplasta"| snake
    rock -->|"aplasta"| human
    rock -->|"impide crecer a"| tree
    rock -->|"aplasta"| wolf
    rock -->|"aplasta"| sponge
    fire -->|"funde"| scissors
    fire -->|"quema"| snake
    fire -->|"quema"| human
    fire -->|"quema"| tree
    fire -->|"quema"| wolf
    fire -->|"quema"| sponge
    fire -->|"quema"| paper
    scissors -->|"corta"| snake
    scissors -->|"corta"| human
    scissors -->|"talla"| tree
    scissors -->|"corta"| wolf
    scissors -->|"corta"| sponge
    scissors -->|"corta"| paper
    scissors -->|"atraviesa"| air
    snake -->|"muerde"| human
    snake -->|"anida en"| tree
    snake -->|"muerde"| wolf
    snake -->|"traga"| sponge
    snake -->|"anida en"| paper
    snake -->|"respira"| air
    snake -->|"bebe"| water
    human -->|"planta"| tree
    human -->|"domestica"| wolf
    human -->|"limpia con"| sponge
    human -->|"escribe"| paper
    human -->|"respira"| air
    human -->|"bebe"| water
    human -->|"mata"| dragon
    tree -->|"resguarda"| wolf
    tree -->|"sobrevive a"| sponge
    tree -->|"se convierte en"| paper
    tree -->|"produce"| air
    tree -->|"bebe"| water
    tree -->|"resguarda"| dragon
    tree -->|"aprisiona"| devil
    wolf -->|"mastica"| sponge
    wolf -->|"mastica"| paper
    wolf -->|"respira"| air
    wolf -->|"bebe"| water
    wolf -->|"corre más que"| dragon
    wolf -->|"muerde"| devil
    wolf -->|"corre más que"| lightning
    sponge -->|"empapa"| paper
    sponge -->|"usa burbujas de"| air
    sponge -->|"absorbe"| water
    sponge -->|"purifica"| dragon
    sponge -->|"purifica"| devil
    sponge -->|"conduce"| lightning
    sponge -->|"limpia"| gun
    paper -->|"abanica"| air
    paper -->|"flota sobre"| water
    paper -->|"reprende"| dragon
    paper -->|"reprende"| devil
    paper -->|"define"| lightning
    paper -->|"prohíbe"| gun
    paper -->|"cubre"| rock
    air -->|"evapora"| water
    air -->|"congela"| dragon
    air -->|"asfixia"| devil
    air -->|"crea"| lightning
    air -->|"deslustra"| gun
    air -->|"erosiona"| rock
    air -->|"apaga"| fire
    water -->|"ahoga"| dragon
    water -->|"ahoga"| devil
    water -->|"conduce"| lightning
    water -->|"oxida"| gun
    water -->|"erosiona"| rock
    water -->|"apaga"| fire
    water -->|"oxida"| scissors
    dragon -->|"ordena a"| devil
    dragon -->|"exhala"| lightning
    dragon -->|"resiste"| gun
    dragon -->|"descansa sobre"| rock
    dragon -->|"exhala"| fire
    dragon -->|"resiste"| scissors
    dragon -->|"engendra"| snake
    devil -->|"lanza"| lightning
    devil -->|"resiste"| gun
    devil -->|"arroja"| rock
    devil -->|"exhala"| fire
    devil -->|"resiste"| scissors
    devil -->|"come"| snake
    devil -->|"posee"| human
    lightning -->|"funde"| gun
    lightning -->|"parte"| rock
    lightning -->|"enciende"| fire
    lightning -->|"funde"| scissors
    lightning -->|"fulmina"| snake
    lightning -->|"fulmina"| human
    lightning -->|"parte"| tree
    gun -->|"apunta a"| rock
    gun -->|"dispara"| fire
    gun -->|"supera a"| scissors
    gun -->|"dispara a"| snake
    gun -->|"dispara a"| human
    gun -->|"apunta a"| tree
    gun -->|"dispara a"| wolf
    style rock fill:#fed7aa,stroke:#334155,color:#111827
    style paper fill:#bae6fd,stroke:#334155,color:#111827
    style scissors fill:#fbcfe8,stroke:#334155,color:#111827
```

</details>

Para ejecutar **100 corridas por combinación**, 400 en total, hasta **60,000 pasos**, con nuevas semillas distintas en toda la suite:

```sh
.venv/bin/python -m scripts.run_extended_batch --runs 100 --max-steps 60000
```

Se utilizan 150 agentes por especie en RPSLS, 100 en RPS-15 y clusters rectangulares por defecto. Aniquilación termina en fijación o al límite; conversión conserva la ventana completa, incluso tras fijación. `--layout random` cambia la distribución; `--master-seed ENTERO` reproduce el calendario de semillas. Por defecto se ejecutan dos combinaciones simultáneas, con tres espacios de trabajo de NetLogo y hasta 4 GB de heap por combinación; `--jobs` y `--threads` permiten ajustar la concurrencia.

La carpeta ignorada `runs/extended-suite-TIMESTAMP/` conserva calendario de semillas, snapshots y hashes de código/modelos, tablas BehaviorSpace y los tres CSV de cada corrida. `progress.json` indica exportaciones completas. Al terminar se generan `analysis/SUMMARY.es.md`, `SUMMARY.md`, `suite-summary.json` y gráficas PNG/PDF; cada combinación añade sus métricas y curvas.

El resumen registra **todo el orden de extinción**, primer y segundo perdedor, ganador observado o deducido, coexistencia, diversidad y picos espectrales descriptivos de la última ventana sin nuevas extinciones. Los empates no se ordenan arbitrariamente y las extinciones no observadas se conservan como censura. Para cada posición se guardan frecuencias sobre todos los ensayos y sobre los resultados observados sin empate, intervalos marginales de Wilson y comparaciones exploratorias con **1/5 o 1/15**; los ocho contrastes se ajustan con Holm. Se usa Monte Carlo multinomial cuando los conteos esperados son pequeños. La asignación fija de clusters puede romper la simetría espacial: estas referencias son hipótesis a contrastar, no probabilidades garantizadas. El primer y segundo perdedor están relacionados; una marginal uniforme no implica que el segundo sea uniforme condicionado al primero.

Para regenerar el resumen sin volver a simular:

```sh
.venv/bin/python -m analysis.analyze_extended_batch runs/extended-suite-TIMESTAMP
```

**Estudio aleatorio comparable y reporte final de las curvas de caída**

Para añadir **300 corridas aleatorias por combinación** (1,200 nuevas), conservando como control separado una suite de 100 corridas por combinación en clusters:

```sh
.venv/bin/python -m scripts.run_extended_batch --runs 300 --layout random --max-steps 60000 \
  --reference-suite runs/extended-suite-CLUSTER-TIMESTAMP \
  --share-with runs/extended-suite-CLUSTER-TIMESTAMP --workspace-budget 8
```

`--reference-suite` conserva el universo real de cada referencia (159 × 159 para RPSLS y 295 × 295 para RPS-15), así como población y densidad; cambia solo la ubicación inicial. Las nuevas semillas son distintas dentro de la suite y respecto a todas las de referencia. Este universo aleatorio de RPS-15 es mayor que su tamaño automático habitual. `--share-with` reserva capacidad para la suite activa; las nuevas combinaciones comienzan cuando hay recursos y registran sus hilos antes de empezar. El estudio suma 1,600 corridas en ocho grupos: 100 en clusters y 300 aleatorias por variante y modo.

Al terminar la simulación y validación, el ejecutor utiliza el código de análisis archivado para generar `analysis/study-report/REPORT.es.md`, `REPORT.md`, `study-report.json`, comparaciones de resultados y figuras PNG/PDF. Para **cada corrida de aniquilación** ajusta el total y cada especie con modelos exponencial, hiperbólico y logístico decreciente. Guarda parámetros absolutos y normalizados, RMSE, R², AICc descriptivo, correlación residual, estado del ajuste y modelo descriptivo preferido. Marca curvas constantes o con caída insuficiente; una inflexión logística no observada no se considera un parámetro identificado.

Los ajustes comparten ventana observada y malla de muestreo dentro de cada variante. Los umbrales poblacionales y plateaus utilizan todos los pasos originales y conservan la censura. Se comparan parámetros de la misma familia de curva entre ubicaciones, con 2,000 remuestreos bootstrap de corridas independientes y pruebas de distribución Mann–Whitney corregidas con Holm en familias separadas para total/especies. Se distingue la variabilidad entre corridas de la incertidumbre de una trayectoria; no detectar diferencias no demuestra equivalencia. Comparar causalmente variantes sigue limitado por sus diferentes poblaciones totales y densidades.

Una suite interrumpida se reanuda con `python -m scripts.run_extended_batch --resume runs/SUITE`. Se conservan los tríos CSV completos y las semillas originales; las corridas faltantes utilizan copias de los modelos con solo las semillas pendientes. Los archivos parciales se trasladan a `interrupted/`, conservando modelos, tablas y logs originales. Cada recuperación registra el código del controlador y los hashes de entrada. Utiliza un gestor de procesos persistente para corridas desatendidas; se rechaza reanudar un ejecutor que siga activo.

Para regenerar el reporte comparativo de suites terminadas:

```sh
.venv/bin/python -m analysis.report_extended_study runs/CLUSTER-SUITE runs/RANDOM-SUITE
```

**¿Por qué construirlo en NetLogo?**

Este es un proyecto académico para explorar cómo un juego conocido, con pocas reglas locales, puede producir dinámicas colectivas de población. NetLogo permite seguir agentes individuales, observar sus encuentros y ver las curvas poblacionales dentro del mismo experimento. Así se conectan las reglas microscópicas con los patrones macroscópicos, idea central de la [simulación basada en agentes](https://www.netlogo.org/about/).

La intención es plantear preguntas reproducibles: ¿cómo influye la separación inicial en el comienzo de los encuentros? ¿Qué cambia si el perdedor desaparece o cambia de especie? ¿Cómo varían la coexistencia, las extinciones, los periodos, las amplitudes y los desfases entre semillas, densidades y ventanas de observación? Las trayectorias y configuraciones guardadas permiten estudiarlo.

**Piedra, papel o tijera: las reglas**

En el juego clásico, dos jugadores eligen una opción simultáneamente:

- **Piedra rompe tijera.**
- **Tijera corta papel.**
- **Papel cubre piedra.**

Dos opciones iguales empatan. Cada opción vence a una y pierde contra otra, formando un ciclo. Las flechas van **del ganador al perdedor**:

```mermaid
flowchart LR
    rock["Piedra"] -->|rompe| scissors["Tijera"]
    scissors -->|corta| paper["Papel"]
    paper -->|cubre| rock
    style rock fill:#fed7aa,stroke:#c2410c,color:#111827,stroke-width:2px
    style paper fill:#bae6fd,stroke:#0284c7,color:#111827,stroke-width:2px
    style scissors fill:#fbcfe8,stroke:#be185d,color:#111827,stroke-width:2px
```

En este modelo, la especie actual del agente representa su opción en cada encuentro por parejas. Las especies iguales conservan su estado. Entre especies distintas, `kill-?` decide si el perdedor muere o adopta la especie del ganador.

Ambas grabaciones usan 200 agentes por especie, rectángulos en Y, semilla 42 y un universo periódico de 100 × 100. Muestran el universo nativo de NetLogo junto con curvas de población de la misma corrida. La reproducción está acelerada.

**Aniquilación — `kill-?` activado**

![Corrida real con aniquilación: desaparecen agentes y disminuye la población total](docs/images/elimination.gif)

2,000 pasos de simulación, con un fotograma cada 20 pasos. Los encuentros entre rivales eliminan al perdedor y la población total disminuye. [Captura estática](docs/images/elimination.png).

**Conversión — `kill-?` apagado**

![Corrida real con conversión: oscilan las poblaciones y el total permanece constante](docs/images/simulation.gif)

4,000 pasos de simulación, con un fotograma cada 25 pasos. Los encuentros convierten al perdedor; las poblaciones fluctúan mientras el total se conserva en 600. [Captura estática](docs/images/simulation.png).

[Detalles y reproducción de las grabaciones](docs/images/README.md)

**Estructura del proyecto**

| Ruta | Contenido |
| --- | --- |
| `rock-paper-scissors.nlogox`, `rock-paper-scissors.nls` | Modelo NetLogo y reglas de los agentes |
| `models/` | Motor y reglas compartidos de las variantes de 5 y 15 especies |
| [analysis/](analysis/README.md) | Código de análisis poblacional |
| `scripts/` | Lotes de simulaciones y grabación de GIF |
| `tests/` | Comprobaciones automáticas |
| `docs/images/` | Demostraciones publicadas |
| `runs/` | Datos locales y resultados generados; excluida de Git |

Ejecuta los comandos de módulos Python desde la raíz del proyecto. El código se versiona en `analysis/`; los resultados de investigación permanecen locales en `runs/analysis/` y **Pendientes de publicar**.

Crea la carpeta `runs` junto al modelo si falta (`mkdir -p runs`). Toda la carpeta queda excluida por `.gitignore`.

Abre **`rock-paper-scissors.nlogox`**, conservando `rock-paper-scissors.nls` y la carpeta `models/` al lado. Solo necesita la extensión CSV incluida en NetLogo. Python es opcional, para el análisis externo.

1. Elige **`initial-layout`**, **`movement-mode`** y **`kill-?`**.
2. Pulsa **Setup**, después **Run / pause**. **Step** avanza un paso.
3. Revisa las gráficas, contadores y registro.
4. Pulsa **Save run CSV** para guardar trayectoria, resumen y configuración en `runs/`, con el timestamp de inicio. No pide nombre ni carpeta.

**Distribuciones iniciales**

| `initial-layout` | Distribución |
| --- | --- |
| `interior-Y` | Rectángulos llenos: piedra arriba a la izquierda, tijera arriba a la derecha y papel abajo |
| `random` | Distribución uniforme al azar por todo el universo, sin reemplazo: un agente por parche inicial |

La Y inicial usa rectángulos de 10 columnas × 20 filas. En el universo de 100 × 100, piedra ocupa x=21–30, y=54–73; tijera x=69–78, y=54–73; papel x=45–54, y=12–31. Los centros están separados unos 120° en un círculo cuyo radio es el 28 % del lado, a unos 48 parches entre sí contando las distancias periódicas. Con otras poblaciones se conservan diez columnas y se agregan filas; la última puede quedar incompleta. Setup rechaza superposiciones o formaciones de Y que alcancen los bordes.

Piedra es un **círculo naranja**, papel un **cuadrado azul** y tijera una **X rosa**. El tamaño dibujado no cambia los encuentros. Los agentes son turtles; los parches son celdas espaciales. Inicialmente, 200 agentes por especie ocupan 200 parches distintos por especie dentro de un universo de 10,000 parches.

**Movimiento: paseo aleatorio o búsqueda de presas**

Las tres variantes comparten los controles implementados en `models/movement.nls`:

| Control | Valor inicial | Significado |
| --- | --- | --- |
| `movement-mode` | `random` | Paseo uniforme al azar o `hunt-prey` para favorecer acercarse a presas |
| `vision-radius` | 20 | Distancia de detección en parches; **0 busca en todo el universo** |
| `attraction-strength` | 2 | Sesgo por distancia entre 0 y 5; **0 reproduce exactamente el paseo aleatorio original** |

En `hunt-prey`, cada agente busca al individuo más cercano de una especie a la que puede vencer, dentro del radio de detección. Los empates en distancia se resuelven al azar. Si no hay presas visibles, da un paso aleatorio uniforme. Cada especie puede perseguir a sus presas y ser perseguida por sus depredadores; no se añade una regla de huida.

La atracción es probabilística. Para cada una de las ocho celdas vecinas $c$, la probabilidad de elegirla es proporcional a $e^{-a d(c,p)}$, donde $a$ es `attraction-strength` y $p$ es la posición de la presa al inicio del paso. Una fuerza mayor favorece las celdas más cercanas al objetivo; todas las direcciones conservan probabilidad positiva. Se mantiene la velocidad de un vecino por paso y todos deciden antes de que alguien se mueva. El azar residual permite encuentros sin obligar a agentes de igual velocidad a una persecución determinista. No se modela una fuerza gravitacional física.

La selección del objetivo y las probabilidades usan la distancia euclidiana periódica más corta, incluso atravesando las fronteras, mediante [distance](https://docs.netlogo.org/dict/distance.html) e [in-radius](https://docs.netlogo.org/dict/in-radius.html) de NetLogo. Setup congela estos controles. El CSV de configuración guarda `movement_mode`, `vision_radius_patches`, `vision_scope`, `attraction_strength` y la regla de movimiento.

Para probarlo, elige `hunt-prey`, deja radio 20 y fuerza 2, y pulsa **Setup** y **Run / pause**. Funciona con ambas distribuciones y con aniquilación o conversión. Los GIF publicados y los estudios existentes utilizan movimiento `random`.

Los dos programas de lotes aceptan `--movement-mode hunt-prey --vision-radius 20 --attraction-strength 2`. Conservan `random` por defecto; los protocolos existentes de BehaviorSpace lo seleccionan explícitamente. Las copias del modelo incluyen el código de movimiento y la reanudación respeta la configuración original. Las comparaciones entre distribuciones rechazan mezclas de dinámicas; los archivos antiguos sin estos campos se interpretan como paseo aleatorio. Para estudiar el efecto del movimiento, mantén iguales población, universo, distribución y regla de interacción, cambiando el movimiento como factor experimental.

**Interacciones y tiempo**

En cada paso todos se mueven primero a uno de los ocho vecinos según la regla de movimiento elegida. Una diagonal cuenta como un paso. Ambos ejes conectan sus bordes. Solo cuenta como contacto terminar en el mismo parche; cruzarse o intercambiar posiciones no cuenta.

Los agentes de cada parche se mezclan al azar y forman parejas sin reutilizarse. Cada agente participa como máximo una vez por paso; si sobra uno, no combate. Cada pareja sigue el ciclo de dominancia anterior; entre iguales hay empate.

| `kill-?` al iniciar | Encuentro decisivo | Población total |
| --- | --- | --- |
| activado, predeterminado | El perdedor muere | Disminuye |
| desactivado | El perdedor adopta la especie, color y forma del ganador | Conserva el total inicial: 3n si las tres poblaciones iniciales son iguales |

No hay nacimientos, mutaciones ni muertes espontáneas. La conversión permite fluctuaciones u oscilaciones; que aparezcan depende del experimento. La corrida termina al quedar una especie (**fixation**) o llegar al límite (**step-limit**, resultado **unresolved**). No pueden extinguirse todos. Paso de extinción `-1` significa que todavía no se observó; una especie ausente desde el inicio tiene paso `0`.

**Relación con los modelos presa–depredador de Lotka–Volterra**

Ambos enfoques estudian cómo las interacciones modifican las poblaciones y pueden producir fluctuaciones con desfases. El [modelo clásico de Lotka–Volterra de dos especies](https://cmp.phys.ufl.edu/PHZ4710/files/unit5/Lotka-Volterra.html) conecta el crecimiento y consumo de presas con el crecimiento de los depredadores por alimentación y su mortalidad. Aquí cada una de las tres especies vence a un rival y pierde frente a otro.

| Aspecto | Lotka–Volterra clásico presa–depredador | Esta simulación |
| --- | --- | --- |
| Estructura de interacción | Una especie presa y una depredadora | Tres especies con dominancia cíclica |
| Representación | Ecuaciones continuas y deterministas, con interacciones de mezcla homogénea | Agentes finitos, movimiento aleatorio o hacia presas, parejas locales y pasos discretos |
| Cambios poblacionales | Reproducción de presas, depredación, reproducción y mortalidad natural de depredadores | Aniquilación o conversión por encuentros; sin nacimientos intrínsecos ni muertes espontáneas |
| Población total | Generalmente cambia | Disminuye con aniquilación; se conserva con conversión |

La conversión tiene una conexión poblacional más cercana con la **competencia cíclica de Lotka–Volterra entre tres especies**, estudiada, por ejemplo, por [Reichenbach, Mobilia y Frey (2006)](https://arxiv.org/abs/q-bio/0605042). Aquí se mantienen explícitos el espacio y el azar de una población finita. Comparar curvas, diversidad, desfases y tiempos de extinción permite explorar las consecuencias de esos supuestos; ver oscilaciones parecidas no basta para establecer dinámicas equivalentes.

<details>
<summary>Opcional: conexión mediante una aproximación de campo medio</summary>

Sean $R$, $P$ y $S$ las poblaciones de piedra, papel y tijera. Si hay mezcla homogénea y los pares decisivos comparten una tasa efectiva $k$, las reglas de conversión sugieren:

$$
\begin{aligned}
\frac{dR}{dt} &\approx kR(S-P), \\
\frac{dP}{dt} &\approx kP(R-S), \\
\frac{dS}{dt} &\approx kS(P-R).
\end{aligned}
$$

Las ganancias y pérdidas se cancelan, por lo que $d(R+P+S)/dt=0$. Bajo la aproximación correspondiente de aniquilación, cada encuentro decisivo elimina un agente:

$$
\frac{d(R+P+S)}{dt} \approx -k(RP+PS+SR).
$$

Estas aproximaciones conectan las reglas con las ecuaciones poblacionales. La simulación de NetLogo resuelve directamente los encuentros locales y conserva las correlaciones espaciales, las cantidades discretas y las fluctuaciones aleatorias.

</details>

**Controles y reproducibilidad**

| Control | Valor inicial | Significado |
| --- | ---: | --- |
| `initial-rocks`, `initial-papers`, `initial-scissors` | 200 cada uno | Enteros no negativos; al menos un agente en total |
| `initial-layout` | `interior-Y` | Rectángulos o distribución aleatoria |
| `movement-mode` | `random` | Paseo aleatorio o `hunt-prey` |
| `vision-radius` | 20 | Radio de detección de presas; 0 significa global |
| `attraction-strength` | 2 | Sesgo por distancia; 0 reproduce exactamente el movimiento aleatorio |
| `kill-?` | activado | Muerte al activar; conversión al desactivar |
| `auto-world-size?` | activado | Ocupación global inicial cercana al 6 %, con espacio para la Y |
| `world-side` | 100 | Parches por lado; manual si desactivas el ajuste automático |
| `seed` | editable | Semilla de posiciones aleatorias, movimiento y encuentros |
| `max-steps` | 20,000 | Límite de pasos |
| `log-every` | 100 | Intervalo del registro visible; también se imprime el paso final |
| `show-log?` | activado | Registro visible y resumen final |
| `save-history?` | activado | Historial de todos los pasos, incluido cero, para exportar |

**Setup fija la distribución, los controles de movimiento, la regla, las cantidades iniciales, la semilla, el límite y la opción de historial de esa corrida.** Después de cambiar `kill-?`, `initial-layout` o cualquier control de movimiento, pulsa Setup. Puedes modificar el registro visible durante una pausa. La misma semilla y parámetros reproducen la trayectoria en la versión probada. Las posiciones de la Y son fijas; las posiciones aleatorias dependen de la semilla.

El tamaño automático parte de `techo(raíz(total inicial / 0.06))`, con mínimo de 30, y aumenta hasta que la distribución elegida quepa. Con 600 agentes hay 100 × 100 parches. Con 3,000 hay 230 × 230 para la Y y 224 × 224 para la distribución aleatoria. La vista mantiene 750 × 750 píxeles y cada gráfica 850 × 350.

**Guardar datos**

**Save run CSV** guarda directamente en `runs/`. **Archivo → Guardar** guarda el modelo de NetLogo. El timestamp es la hora local de Setup, con formato `AAAA-MM-DD_HH-mm-ss-SSS`. Volver a guardar actualiza los tres archivos; un sufijo numérico evita reutilizar nombres existentes de otra exportación.

| Sufijo | Contenido |
| --- | --- |
| `-populations.csv` | Cada paso desde cero: poblaciones, total, muertes, encuentros y conversiones, por paso y acumulados |
| `-summary.csv` | Último estado observado, extinciones, timestamp, cantidades iniciales, semilla, distribución y regla |
| `-config.csv` | Configuración inicial congelada: universo y parches, ocupación por especie, densidad, semilla, versión, fronteras, distribución, controles de movimiento, reglas y formas |

Exporta antes de reiniciar o cerrar: **guardar en disco todavía requiere pulsar Save run CSV**. Si organizas corridas en una carpeta, mueve juntos los tres archivos. Los CSV antiguos siguen siendo legibles. El analizador busca configuración y resumen junto al CSV de poblaciones.

**Muchas corridas**

El lote predeterminado ejecuta **200 corridas con aniquilación**, 200 agentes por especie, distribución aleatoria en un universo periódico de 100 × 100 y una semilla aleatoria distinta por corrida. Cada una se detiene en la **primera extinción**: registra al primer perdedor y deduce el ganador eventual entre las dos especies restantes. El límite de seguridad es de 100,000 pasos; si todavía quedan tres especies, el caso sigue sin resolver.

Después de instalar las dependencias de análisis indicadas abajo, ejecuta:

```sh
.venv/bin/python -m scripts.run_batch --runs 200
```

Cada ejecución genera una nueva semilla maestra aleatoria y toma semillas de 31 bits sin repetir. La carpeta `runs/batch-*`, nombrada con timestamp, conserva `seeds.csv`, `manifest.json`, una copia del modelo, la tabla de BehaviorSpace, los CSV de población/configuración/resumen de cada corrida, `run-outcomes.csv` y `batch-results.png`/`.pdf`. Las gráficas muestran frecuencias de ganadores y primeros perdedores con intervalos marginales de Wilson al 95 %, tiempos de primera extinción y supervivientes previstos. Todos los datos generados quedan en `runs/`, excluida de Git.

Usa `--master-seed ENTERO` para reproducir la lista de semillas, `--layout interior-Y` para rectángulos o `--runs NÚMERO` para cambiar el tamaño del lote. Para regenerar gráficas sin nuevas simulaciones: `.venv/bin/python -m scripts.run_batch --analyze-only runs/batch-TIMESTAMP`. La comparación con 1/3 requiere distribución aleatoria y cantidades iniciales iguales; los ganadores deducidos se distinguen de la fijación observada.

Tools → BehaviorSpace también incluye **`200-first-loss-random-kill`**, que usa `new-seed` antes de cada Setup y la misma detención temprana. Sus CSV individuales se guardan automáticamente en `runs/`; selecciona también una ruta dentro de `runs/` para la tabla. El programa Python garantiza además que no se repitan semillas dentro del lote y conserva su lista y una copia del modelo.

Para **200 corridas de conversión de exactamente 30,000 pasos**, con semillas aleatorias distintas:

```sh
.venv/bin/python -m scripts.run_batch --mode convert --runs 200 --max-steps 30000
```

Usa 200 agentes por especie, inicio aleatorio y `kill-?` apagado. A diferencia del lote de aniquilación, continúa hasta el horizonte solicitado incluso si ocurre fijación y conserva todos los pasos desde cero. La población sigue en 600. El equivalente en BehaviorSpace es `200-horizon-random-convert`. Su procedimiento `go-for-horizon` solo cambia la detención del lote; Run interactivo sigue parando en la fijación.

Cada carpeta `runs/batch-convert-*` incluye los 600 CSV individuales y el análisis automático: `analysis/run-metrics.csv`, `species-metrics.csv`, `time-block-metrics.csv`, 200 informes JSON, `ensemble-dynamics.csv`, `batch-results.png`/`.pdf` y diagnósticos de frecuencia y fase. Los espectros usan la coexistencia; las colas posteriores a la extinción quedan fuera de la estimación de frecuencias. Los bloques de igual duración muestran cambios temporales. Los tiempos de primera extinción quedan censurados al llegar al horizonte. Los máximos espectrales y ajustes armónicos son descriptivos; se informa la cantidad de ciclos y la calidad del ajuste. Para repetir el análisis: `python -m scripts.run_batch --analyze-only CARPETA` o `python -m analysis.analyze_conversion_batch CARPETA`.

Para comparar **mesetas y formas de caída con aniquilación**, ejecuta otro lote con `--layout interior-Y` y después:

```sh
.venv/bin/python -m analysis.compare_decay_batches runs/LOTE-ALEATORIO runs/LOTE-RECTANGULOS \
  --output runs/analysis/elimination-layout-comparison
```

La comparación registra primera muerte, tiempos para perder 1 %, 10 %, 50 % y 90 % de la población, anchuras del descenso e intervalos bootstrap entre semillas. Grafica el tiempo absoluto, la alineación al perder el 10 % y una escala temporal adicional basada en la duración entre perder el 10 % y el 50 %. Solo utiliza ventanas observadas en todas las corridas. Los ajustes exponencial, hiperbólico y logístico decreciente usan la misma malla en todas las curvas; las puntuaciones son descriptivas porque los residuos están correlacionados. Las gráficas por especie permiten revisar diferencias entre los brazos fijos de la Y.

Tools → BehaviorSpace incluye `100-runs` (Y + muerte), `100-runs-random-kill`, `100-runs-clusters-convert` y `100-runs-random-convert`. Cada uno usa semillas del 1 al 100, 200 agentes por especie, tamaño automático y límite de 20,000 pasos. `100-trajectories` registra cada paso del caso Y + muerte; puedes editarlo para otras combinaciones. `smoke-test` y `smoke-test-random-convert` son pruebas cortas.

BehaviorSpace exporta su propio CSV con timestamps, dimensiones reales y conversiones. Desactiva el registro visible y la copia del historial para ahorrar recursos. Ejecuta una configuración por lote para comparar claramente:

```sh
mkdir -p runs
/opt/netlogo/lib/runtime/bin/java -Xmx1024m -XX:ActiveProcessorCount=2 \
  -Djava.awt.headless=true -Dnetlogo.extensions.dir=/opt/netlogo/extensions \
  --class-path '/opt/netlogo/lib/app/*' org.nlogo.headless.Main \
  --model "$PWD/rock-paper-scissors.nlogox" \
  --experiment 100-runs-random-convert --threads 1 \
  --table "$PWD/runs/batch.csv"
python3 -m analysis.summarize_batch runs/batch.csv --json runs/statistics.json
```

El resumen usa la biblioteca estándar, cuenta cada corrida una vez por su último paso e informa resultados observados, casos sin resolver o incompletos, frecuencias con intervalos de Wilson y tiempos de fijación de las corridas resueltas. La sección separada `definitive_outcomes` también clasifica los estados de dos especies por las reglas de dominancia. Detecta parámetros mezclados. Mantiene los casos con tres especies en el denominador como sin resolver. Repetir una semilla con los mismos parámetros repite la misma realización.

**Resultados de análisis — Pendiente de publicar**

Aquí publicaremos los análisis y las figuras científicas que seleccionemos después de revisarlos. Los datos de las corridas, las carpetas de resultados y las bitácoras locales quedan excluidos de este primer envío. Los scripts siguientes permiten generar resultados con tus propias corridas.

**Ajustes de curvas y gráficas científicas**

El análisis opcional necesita Python 3.12+ y estas dependencias:

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-analysis.txt
.venv/bin/python -m analysis.analyze_run runs/ID-DE-CORRIDA-populations.csv --output runs/analysis/curve-analysis
```

Compara tres ajustes por mínimos cuadrados no lineales, con límites y varios puntos iniciales, para cada curva decreciente y el total:

- Exponencial: `c + a exp(-k t)`.
- Hiperbólico: `c + a / (1 + k t)`.
- Logístico decreciente: `c + a / (1 + exp(k (t - t0)))`.

Genera **`curves-and-fits.png`**, un **PDF** vectorial, **`fits.csv`**, **`predictions.csv`** y **`fit-summary.json`**: parámetros, RMSE, R², AICc descriptivo, autocorrelación de residuos, límites del optimizador y versiones del software. La figura muestra observaciones, ajustes y residuos. Las series constantes, de conversión o no monótonas se grafican sin imponer una curva decreciente.

Los ajustes describen el intervalo observado. La correlación temporal de los residuos hace que AICc sea una comparación descriptiva, no una prueba de verosimilitud calibrada. Un R² alto no identifica el mecanismo ni un ganador futuro.

Para conversión, ejecuta `.venv/bin/python -m analysis.analyze_oscillations runs/ID-DE-CORRIDA-populations.csv`. Archiva la instantánea y calcula periodos dominantes, fases, amplitud, diversidad y tasas de conversión en `runs/analysis/`. `analysis/compare_oscillations.py` compara dos informes sobre la misma ventana temporal.

**Verificación**

Las pruebas utilizan el motor y el Java incluidos en NetLogo:

```sh
/opt/netlogo/lib/runtime/bin/java -Xmx512m -XX:ActiveProcessorCount=2 \
  -Djava.awt.headless=true -Dnetlogo.extensions.dir=/opt/netlogo/extensions \
  --class-path '/opt/netlogo/lib/app/*' \
  tests/VerifyModel.java "$PWD/rock-paper-scissors.nlogox"
```

Repite el comando con `tests/VerifyVariants.java` y `tests/VerifyExports.java` para las variantes y las exportaciones. Ejecuta `.venv/bin/python -m unittest discover -s tests -p 'test_*.py'` para tablas, interfaz y ajustes sintéticos. Se comprueban reglas, conservación del total con conversión, distribuciones, reproducibilidad, separación periódica, formas tras conversión, configuración congelada, historial, timestamps, CSV, detención y recuperación de una curva logística conocida.

`tests/VerifyMovement.java` recibe la ruta de cualquiera de los tres modelos con el mismo comando Java. Comprueba presas locales/globales, distancias periódicas, pasos ponderados, decisiones simultáneas, encuentros, conservación, configuración congelada y reproducción por semilla. Doce hashes anteriores al cambio verifican historiales, estados de los agentes y continuación del generador aleatorio para ambas distribuciones y reglas. La fuerza cero también debe reproducir exactamente el paseo aleatorio.

`tests/VerifyHorizon.java` comprueba que el horizonte fijo reproduce la dinámica ordinaria antes de la fijación, conserva la cola absorbente y los tiempos de extinción, y termina en el paso solicitado. Las pruebas del análisis por lotes rechazan historiales incompletos, pérdida poblacional, contadores inconsistentes y reapariciones espontáneas; también comprueban umbrales de la meseta y la comparación bootstrap.

Adapta `/opt/netlogo` para otra instalación. La [guía oficial de BehaviorSpace](https://docs.netlogo.org/behaviorspace) explica los experimentos y las opciones de terminal.

**Flujo de desarrollo**

Los cambios se trabajan en ramas `feature/<nombre>` y llegan a `main` mediante pull requests. Consulta [CONTRIBUTING.md](CONTRIBUTING.md) para el flujo y los comandos de validación.
