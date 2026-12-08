// Avisos dos alertas na aba aberta: toast na tela, som e Notification API do navegador.
// Web push (aba fechada) fica para depois da hospedagem online.

export interface Aviso {
  id: number;
  mensagem: string;
}

let proximo = 0;
let avisos: Aviso[] = [];
const ouvintes = new Set<() => void>();

export function assinarAvisos(fn: () => void): () => void {
  ouvintes.add(fn);
  return () => ouvintes.delete(fn);
}
export function lerAvisos(): Aviso[] {
  return avisos;
}
export function dispensarAviso(id: number): void {
  avisos = avisos.filter((a) => a.id !== id);
  for (const fn of [...ouvintes]) fn();
}

function bipe(): void {
  try {
    const Ctx = (window as unknown as { AudioContext?: typeof AudioContext }).AudioContext;
    if (!Ctx) return;
    const ctx = new Ctx();
    const osc = ctx.createOscillator();
    const ganho = ctx.createGain();
    osc.frequency.value = 880;
    ganho.gain.value = 0.08;
    osc.connect(ganho).connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.18);
    osc.onended = () => void ctx.close();
  } catch {
    /* som é opcional: o navegador pode bloquear sem gesto do usuário */
  }
}

export function permissaoNotificacao(): NotificationPermission | "indisponivel" {
  return typeof Notification === "undefined" ? "indisponivel" : Notification.permission;
}

export async function pedirPermissaoNotificacao(): Promise<NotificationPermission | "indisponivel"> {
  if (typeof Notification === "undefined") return "indisponivel";
  return Notification.requestPermission();
}

/** Mostra o aviso nas três formas; cada uma falha em silêncio sem derrubar as outras. */
export function emitirAviso(mensagem: string): void {
  proximo += 1;
  const aviso = { id: proximo, mensagem };
  avisos = [...avisos.slice(-4), aviso];
  for (const fn of [...ouvintes]) fn();
  setTimeout(() => dispensarAviso(aviso.id), 12_000);
  bipe();
  try {
    if (typeof Notification !== "undefined" && Notification.permission === "granted") {
      new Notification("Alerta", { body: mensagem });
    }
  } catch {
    /* ignorado */
  }
}
