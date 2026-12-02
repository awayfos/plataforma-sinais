/** Faixa obrigatória dos textos jurídicos ainda não revisados. */
export function Rascunho() {
  return (
    <div role="note" className="mb-8 rounded-md border border-alerta/40 bg-alerta/10 px-4 py-3 text-sm text-alerta">
      <strong className="font-semibold">Rascunho — revisar com advogado.</strong> Este texto ainda não passou por revisão
      jurídica e não tem validade até a versão final ser publicada. Itens entre colchetes precisam ser preenchidos.
    </div>
  );
}
