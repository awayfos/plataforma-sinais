// Valor observável mínimo para useSyncExternalStore: o gráfico (imperativo, fora do ciclo do React) publica e
// só o pedaço da tela que lê o valor re-renderiza — sem setState dentro de efeitos.
export class Loja<T> {
  private ouvintes = new Set<() => void>();

  constructor(private valor: T) {}

  readonly ler = (): T => this.valor;

  readonly assinar = (fn: () => void): (() => void) => {
    this.ouvintes.add(fn);
    return () => this.ouvintes.delete(fn);
  };

  definir(valor: T): void {
    if (Object.is(valor, this.valor)) return;
    this.valor = valor;
    for (const fn of [...this.ouvintes]) fn();
  }
}
