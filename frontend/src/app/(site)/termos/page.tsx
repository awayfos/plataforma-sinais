import type { Metadata } from "next";
import Link from "next/link";
import { TextoLegal } from "@/components/site/TextoLegal";

export const metadata: Metadata = { title: "Termos de Uso", alternates: { canonical: "/termos" } };

export default function Termos() {
  return (
    <TextoLegal titulo="Termos de Uso" versao="2026-12-01-rascunho">
      <p>
        Estes Termos regulam o uso da Plataforma Sinais (&quot;Plataforma&quot;), oferecida por <strong>[RAZÃO SOCIAL]</strong>,
        inscrita no CNPJ <strong>[CNPJ]</strong>, com sede em <strong>[ENDEREÇO]</strong> (&quot;nós&quot;). Ao criar uma conta você
        declara ter lido e aceitado estes Termos, a <Link href="/privacidade" className="text-ouro">Política de Privacidade</Link> e
        o <Link href="/aviso-de-risco" className="text-ouro">Aviso de Risco</Link>.
      </p>
      <h2>1. O que é a Plataforma</h2>
      <p>
        A Plataforma é um serviço de <strong>análise de mercado e educação em criptoativos</strong>: mostra dados de preço
        públicos, indicadores técnicos calculados por nós, estatísticas históricas e conteúdo didático. Ela{" "}
        <strong>não</strong> é corretora, consultoria, gestora ou distribuidora de valores mobiliários; não executa ordens,
        não recebe nem administra recursos de usuários e não tem parceria nem recebe comissão de corretoras.
      </p>
      <h2>2. Não é recomendação de investimento</h2>
      <p>
        Nenhuma informação da Plataforma é recomendação, oferta ou garantia de resultado. Estimativas de probabilidade são
        medidas estatísticas de desempenho passado, sujeitas a erro, e só aparecem quando passam nos critérios de validação
        descritos na página de Transparência. Toda decisão de operar é exclusivamente sua, assim como o risco.
      </p>
      <h2>3. Conta e acesso</h2>
      <ul>
        <li>Você precisa ter 18 anos ou mais e informar dados verdadeiros.</li>
        <li>A conta é pessoal e intransferível; o número de sessões simultâneas é limitado.</li>
        <li>Você é responsável por manter sua senha em sigilo.</li>
        <li>Podemos suspender contas usadas para fraude, compartilhamento, raspagem de dados ou violação destes Termos.</li>
      </ul>
      <h2>4. Planos, pagamento e cancelamento</h2>
      <ul>
        <li>O acesso é vendido por período (ex.: 30 dias), pago por Pix pelo Mercado Pago. Não há renovação automática.</li>
        <li>O acesso é liberado após a confirmação do pagamento. Renovações somam os dias restantes.</li>
        <li>
          <strong>Direito de arrependimento:</strong> você pode desistir em até 7 (sete) dias da contratação, com devolução
          integral, conforme o art. 49 do Código de Defesa do Consumidor. Pedido pelo e-mail <strong>[E-MAIL DE SUPORTE]</strong>.
        </li>
        <li>Estornos e contestações encerram o acesso correspondente ao pagamento estornado.</li>
        <li>[REGRAS DE REEMBOLSO APÓS 7 DIAS — DEFINIR COM O ADVOGADO]</li>
      </ul>
      <h2>5. Disponibilidade</h2>
      <p>
        Trabalhamos para manter a Plataforma disponível, mas ela depende de fontes de dados de terceiros (como a Binance) e
        de infraestrutura que pode falhar. Não garantimos disponibilidade ininterrupta nem ausência de atrasos nos dados.
      </p>
      <h2>6. Propriedade intelectual</h2>
      <p>
        O software, os textos, os cursos e a marca pertencem a nós ou a nossos licenciantes. É proibido copiar,
        redistribuir ou revender o conteúdo, inclusive sinais e análises.
      </p>
      <h2>7. Responsabilidade</h2>
      <p>
        Na máxima extensão permitida pela lei, não respondemos por perdas decorrentes de decisões de investimento tomadas
        pelo usuário. [LIMITAÇÃO DE RESPONSABILIDADE — REVISAR COM O ADVOGADO À LUZ DO CDC]
      </p>
      <h2>8. Alterações e foro</h2>
      <p>
        Podemos alterar estes Termos; mudanças relevantes serão avisadas com antecedência. Fica eleito o foro do domicílio
        do consumidor. [CONFIRMAR COM O ADVOGADO]
      </p>
      <h2>9. Contato</h2>
      <p>Dúvidas: <strong>[E-MAIL DE SUPORTE]</strong>.</p>
    </TextoLegal>
  );
}
