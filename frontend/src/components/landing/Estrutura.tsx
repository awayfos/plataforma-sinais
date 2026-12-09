import Link from "next/link";
import { Marca } from "@/components/ui/Marca";
import { AcoesTopo } from "./AcoesTopo";

export function TopoLanding() {
  return (
    <header className="wrap topo">
      <Link href="/" className="topo-marca" aria-label="RAVORA, início">
        <Marca compacta className="[&_img]:size-[34px]" />
        <span className="marca" aria-hidden="true">
          RAVORA
        </span>
      </Link>
      <nav aria-label="Seções">
        <a href="#recursos">Recursos</a>
        <a href="#transparencia">Transparência</a>
        <a href="#planos">Planos</a>
        <a href="#faq">Dúvidas</a>
      </nav>
      <AcoesTopo />
    </header>
  );
}

export function RodapeLanding() {
  return (
    <footer className="rodape">
      <div className="wrap">
        <span className="marca">
          <Marca compacta className="[&_img]:size-[22px]" />
          RAVORA
        </span>
        <Link href="/termos">Termos de uso</Link>
        <Link href="/privacidade">Privacidade</Link>
        <Link href="/aviso-de-risco">Aviso de risco</Link>
        <Link href="/transparencia">Transparência</Link>
        <p>
          Operar opções binárias, spot ou futuros tem alto risco e você pode perder valor investido. A RAVORA é uma ferramenta de análise e
          educação: não é recomendação de investimento e não promete ganhos.
        </p>
      </div>
    </footer>
  );
}
