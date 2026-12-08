import type { Metadata } from "next";
import { TextoLegal } from "@/components/site/TextoLegal";

export const metadata: Metadata = { title: "Política de Privacidade", alternates: { canonical: "/privacidade" } };

export default function Privacidade() {
  return (
    <TextoLegal titulo="Política de Privacidade" versao="2026-12-01-rascunho">
      <p>
        Esta Política explica como tratamos dados pessoais na RAVORA, conforme a Lei Geral de Proteção de Dados
        (Lei nº 13.709/2018 — LGPD).
      </p>
      <h2>1. Controlador e encarregado</h2>
      <ul>
        <li>Controlador: <strong>[RAZÃO SOCIAL]</strong>, CNPJ <strong>[CNPJ]</strong>, <strong>[ENDEREÇO]</strong>.</li>
        <li>Encarregado (DPO): <strong>[NOME]</strong> — <strong>[E-MAIL DO ENCARREGADO]</strong>.</li>
      </ul>
      <h2>2. Dados que coletamos</h2>
      <ul>
        <li><strong>Cadastro:</strong> nome, e-mail e senha (guardada só como hash Argon2id, nunca em texto).</li>
        <li><strong>Consentimento:</strong> data, hora, IP e versão dos Termos e desta Política aceitos.</li>
        <li><strong>Acesso e segurança:</strong> IP, navegador (user agent), data e hora de login, logout e tentativas falhas.</li>
        <li><strong>Pagamentos:</strong> plano, valor, situação e identificador do pagamento no Mercado Pago. Não recebemos nem guardamos dados bancários ou de cartão.</li>
        <li><strong>Preferências:</strong> modo de exibição, layout do gráfico, desenhos e, quando houver, o diário de operações que você mesmo registrar.</li>
      </ul>
      <h2>3. Para que usamos e com qual base legal</h2>
      <ul>
        <li>Prestar o serviço contratado e manter sua conta — execução de contrato (art. 7º, V).</li>
        <li>Segurança, prevenção a fraude e limite de sessões — legítimo interesse (art. 7º, IX).</li>
        <li>Registros de acesso — cumprimento de obrigação legal (Marco Civil da Internet, art. 15).</li>
        <li>Registros de pagamento — obrigação legal e fiscal (art. 7º, II).</li>
        <li>E-mails de serviço (confirmação, redefinição de senha) — execução de contrato. Não enviamos marketing sem consentimento específico.</li>
      </ul>
      <h2>4. Compartilhamento</h2>
      <ul>
        <li>Mercado Pago (processamento do Pix): nome, e-mail, valor e referência do pagamento. O Mercado Pago mantém os dados do pagador segundo a política dele, fora do nosso controle.</li>
        <li>Provedor de e-mail [NOME DO PROVEDOR SMTP]: seu e-mail e o conteúdo das mensagens de serviço.</li>
        <li>Hospedagem: Oracle Cloud [REGIÃO], onde os dados ficam armazenados.</li>
        <li>Autoridades, quando houver ordem legal.</li>
      </ul>
      <p>Não vendemos dados pessoais. Não usamos rastreadores de publicidade.</p>
      <h2>5. Por quanto tempo guardamos</h2>
      <ul>
        <li>Dados da conta: enquanto a conta existir.</li>
        <li>Registros de acesso: 6 meses (Marco Civil), [PRAZO MAIOR SE O ADVOGADO RECOMENDAR].</li>
        <li>Pagamentos: 5 anos (obrigação fiscal), mesmo após a exclusão da conta, sem os demais dados pessoais.</li>
        <li>Backups: cifrados e mantidos por 14 dias; dados apagados ou anonimizados continuam neles até esse prazo vencer.</li>
      </ul>
      <h2>6. Seus direitos</h2>
      <p>
        Você pode pedir confirmação do tratamento, acesso, correção, anonimização, portabilidade, eliminação, informação
        sobre compartilhamento e revogação do consentimento (art. 18). A cópia dos seus dados pode ser baixada por você
        mesmo, em formato JSON, na sua conta. Pedidos de exclusão: <strong>[E-MAIL DO ENCARREGADO]</strong>; respondemos em até
        15 dias. Você também pode reclamar à ANPD.
      </p>
      <h2>7. Segurança</h2>
      <p>
        HTTPS em todas as páginas, senhas com Argon2id, cookies de sessão protegidos, segundo fator obrigatório para
        administradores, segredos cifrados e backups diários. Nenhum sistema é 100% seguro; em caso de incidente
        relevante, avisaremos os titulares e a ANPD.
      </p>
      <h2>8. Cookies</h2>
      <p>
        Usamos só cookies estritamente necessários: sessão, proteção contra CSRF e &quot;dispositivo confiável&quot; (segurança do
        login). Não usamos cookies de publicidade nem de análise de terceiros.
      </p>
      <h2>9. Alterações</h2>
      <p>Mudanças relevantes serão avisadas por e-mail ou na Plataforma.</p>
    </TextoLegal>
  );
}
