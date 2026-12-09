/** Divulgação honesta: enquanto nenhum modelo for aprovado, não há sinais nem histórico de acertos. */
export function AvisoSemSinais() {
  return (
    <p data-testid="aviso-sem-sinais">
      <strong style={{ color: "#f2f4f8" }}>Hoje nenhum modelo foi aprovado.</strong> Por isso o painel mostra ESPERAR em
      todas as expirações e ainda não existe histórico de sinais. Dizemos isso aqui porque é a verdade.
    </p>
  );
}
