# Plantilla BDD para una skill

Copiá este bloque en la spec antes de escribir código. Un escenario describe comportamiento observable, no la implementación.

## Escenario: <nombre>

DADO <estado inicial observable, con los datos que ya existen>

CUANDO <una sola acción del usuario o del sistema>

ENTONCES <resultado verificable>

Y <efecto que no tiene que ocurrir, si aplica>

## Reglas para escribir el escenario

- El DADO se puede armar en un fixture, sin mirar código privado.
- El CUANDO nombra el comando, el endpoint o el evento. No nombra funciones internas.
- El ENTONCES se puede afirmar con un test. Si hace falta un párrafo para explicarlo, partí el escenario.
- Un escenario cubre un camino. El caso feliz y el rechazo van separados.
