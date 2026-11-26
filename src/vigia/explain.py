"""Explicación en lenguaje de negocio (determinista, sin IA) y recomendación de revisión, en cuatro idiomas.

Regla de oro: ningún término técnico llega al usuario. La traducción está en docs/DICCIONARIO_NEGOCIO.md.
Estas plantillas son además la "ficha de hechos" que recibe el modelo generativo: la IA solo puede
reformular lo que aquí está calculado, nunca inventar cifras ni causas.

Idiomas: es (base), pt, it y en. Las tres últimas se guardan en columnas con sufijo (titulo_pt, explicacion_en…).
"""
from __future__ import annotations

import math
import re

import pandas as pd

IDIOMAS = ("es", "pt", "it", "en")

TIPOS = {
    "es": {"puntual": "Día atípico", "cambio_nivel": "Cambio de nivel sostenido", "cambio_tendencia": "Cambio de tendencia",
           "recuperacion": "Vuelta a niveles previos", "mercado": "Movimiento general del mercado"},
    "pt": {"puntual": "Dia atípico", "cambio_nivel": "Mudança de nível sustentada", "cambio_tendencia": "Mudança de tendência",
           "recuperacion": "Regresso aos níveis anteriores", "mercado": "Movimento geral do mercado"},
    "it": {"puntual": "Giorno anomalo", "cambio_nivel": "Cambio di livello stabile", "cambio_tendencia": "Cambio di tendenza",
           "recuperacion": "Ritorno ai livelli precedenti", "mercado": "Movimento generale del mercato"},
    "en": {"puntual": "Unusual day", "cambio_nivel": "Sustained level shift", "cambio_tendencia": "Trend change",
           "recuperacion": "Back to previous levels", "mercado": "Market-wide movement"},
}
TIPO_NEGOCIO = TIPOS["es"]
FLAGS = {
    "es": {"festivo": "festivo", "no_lectivo": "periodo no lectivo", "evento": "evento señalado", "campania": "campaña activa"},
    "pt": {"festivo": "feriado", "no_lectivo": "período sem aulas", "evento": "evento assinalado", "campania": "campanha ativa"},
    "it": {"festivo": "festivo", "no_lectivo": "periodo senza scuola", "evento": "evento particolare", "campania": "campagna attiva"},
    "en": {"festivo": "holiday", "no_lectivo": "school break", "evento": "notable event", "campania": "active campaign"},
}
FLAG_NEGOCIO = FLAGS["es"]
CANALES = {
    "pt": {"Todos los canales": "Todos os canais", "Para llevar": "Para levar"},
    "it": {"Todos los canales": "Tutti i canali", "Para llevar": "Da asporto"},
    "en": {"Todos los canales": "All channels", "Sala": "Dine-in", "Para llevar": "Takeaway", "Drive": "Drive-thru", "Autoking": "Drive-thru", "Domicilio": "Delivery"},
}
MERCADO = {"es": "Mercado", "pt": "Mercado", "it": "Mercato", "en": "Market"}
MESES = {
    "es": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
    "pt": ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"],
    "it": ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"],
    "en": ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"],
}
DIAS = {
    "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
    "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"],
    "it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"],
    "en": ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"],
}

# Frases. Cada idioma tiene las mismas claves; el español es el texto de siempre.
T = {
    "es": dict(
        sujeto="{canal} de {rest}", cae="cae", sube="sube",
        t_dia="{suj}: {verbo} {p} el {f}", t_vuelta="{suj}: vuelve hacia su nivel previo desde el {f}",
        t_cambio="{suj}: {verbo} {p} {forma} desde el {f}", gradual="de forma gradual", sostenida="de forma sostenida",
        menos="menos", mas="más", un_dia="el {dia} {f}", rango="entre el {f0} y el {f1} ({d} días)",
        e_dia="{suj} vendió {real} {cuando}, un {p} {mas} de lo habitual para esos días ({esp}). Diferencia: {imp}. ",
        varios="Afecta a varios canales: {c}. ",
        e_mercado=("El {f}, los {n} restaurantes de {zona} vendieron{donde} un {p} {mas} de lo habitual ({imp} en total)."
                   "{otros} Es un movimiento general, no de un local concreto: por eso es una sola alerta y no una por restaurante."),
        m_donde=" en {canal}", m_otros=" También se ve en: {c}.",
        abierta="y sigue abierta", hasta="hasta el {f}",
        e_vuelta=("Desde el {f}, {suj} vende un {p} {mas} que en las semanas anteriores. Encaja con una vuelta a su nivel tras un "
                  "cambio previo de signo contrario. Alerta informativa: confirma que el episodio anterior se ha cerrado."),
        e_tend="{suj} viene {pg} ventas poco a poco desde el {f} ({d} días, {estado}): ya está un {p} {pos} de su nivel anterior. ",
        perdiendo="perdiendo", ganando="ganando", debajo="por debajo", encima="por encima",
        e_nivel="Desde el {f}, {suj} vende de forma sostenida un {p} {pos} de su nivel anterior ({d} días, {estado}). ",
        acumula="Acumula {imp} frente a lo esperado. ", proy="Si sigue igual, serán unos {x} en las próximas 4 semanas. ",
        p_tickets="Viene del número de tickets ({tk}); el ticket medio se mantiene ({tm}).",
        p_medio="El número de tickets es normal ({tk}); lo que cambia es el ticket medio ({tm}).",
        p_ambos="Se mueven tanto los tickets ({tk}) como el ticket medio ({tm}).",
        c_normal="Los restaurantes comparables se comportaron con normalidad, así que es algo propio de este local.",
        c_mueven=("Los restaurantes comparables se movieron un {p} en el mismo periodo; "
                  "esa parte ya está descontada, la cifra es lo propio de este local."),
        c_cal="Coincide con {c}{n}; su efecto habitual ya está descontado.", c_sin="No coincide con festivos, eventos ni campañas.",
        c_cerca="Ojo: está pegada a un festivo o evento (posible efecto puente).",
        r_mercado=("No revisar local a local. Buscar la causa común: meteorología, huelgas o eventos, incidencia general de "
                   "TPV o de plataformas de delivery, o un festivo/evento que falte en el calendario."),
        r_vuelta="Sin acción. Cerrar el seguimiento del episodio anterior y anotar la causa si se conoció.",
        r_carga="Antes de nada, confirmar que no es un fallo de carga de datos o un cierre no registrado",
        r_medio_cae="Revisar promociones y cupones activos, precios cargados en TPV y plataformas, y roturas de stock de productos de mayor precio",
        r_medio_sube="Verificar que precios y promociones están bien cargados; si es correcto, identificar qué productos lo explican",
        r_delivery="Revisar disponibilidad en las plataformas (tienda pausada, horario, radio de reparto), tiempos de preparación y valoraciones",
        r_drive="Revisar el carril (interfono, TPV, accesos u obras) y los tiempos de servicio",
        r_todos="Confirmar si hubo cierre total o parcial (avería, personal, suministro)",
        r_entorno="Si no, mirar el entorno: obras, accesos, apertura de competencia, cambios en el centro comercial",
        r_sala="Revisar horario real de apertura, incidencias en sala (kioscos, TPV, climatización) y cambios en el entorno",
        r_sube="Identificar la causa (evento local, cierre de un competidor, acción comercial) y asegurar stock y turnos",
        r_replicar="Si es sostenida, valorar si se puede replicar en locales comparables",
        r_tend="Abrir seguimiento semanal: la deriva es gradual y no se aprecia mirando día a día",
        r_puente="Comprobar si es un puente no recogido en el calendario",
    ),
    "pt": dict(
        sujeto="{canal} de {rest}", cae="cai", sube="sobe",
        t_dia="{suj}: {verbo} {p} em {f}", t_vuelta="{suj}: volta ao nível anterior desde {f}",
        t_cambio="{suj}: {verbo} {p} {forma} desde {f}", gradual="de forma gradual", sostenida="de forma sustentada",
        menos="menos", mas="mais", un_dia="na {dia}, {f}", rango="entre {f0} e {f1} ({d} dias)",
        e_dia="{suj} vendeu {real} {cuando}, {p} {mas} do que o habitual para esses dias ({esp}). Diferença: {imp}. ",
        varios="Afeta vários canais: {c}. ",
        e_mercado=("Em {f}, os {n} restaurantes de {zona} venderam{donde} {p} {mas} do que o habitual ({imp} no total)."
                   "{otros} É um movimento geral, não de um restaurante concreto: por isso é um único alerta e não um por restaurante."),
        m_donde=" em {canal}", m_otros=" Também se vê em: {c}.",
        abierta="e continua aberto", hasta="até {f}",
        e_vuelta=("Desde {f}, {suj} vende {p} {mas} do que nas semanas anteriores. Corresponde a um regresso ao seu nível após "
                  "uma mudança anterior de sinal contrário. Alerta informativo: confirma que o episódio anterior terminou."),
        e_tend="{suj} está a {pg} vendas pouco a pouco desde {f} ({d} dias, {estado}): já está {p} {pos} do seu nível anterior. ",
        perdiendo="perder", ganando="ganhar", debajo="abaixo", encima="acima",
        e_nivel="Desde {f}, {suj} vende de forma sustentada {p} {pos} do seu nível anterior ({d} dias, {estado}). ",
        acumula="Acumula {imp} face ao esperado. ", proy="Se continuar igual, serão cerca de {x} nas próximas 4 semanas. ",
        p_tickets="Vem do número de tickets ({tk}); o ticket médio mantém-se ({tm}).",
        p_medio="O número de tickets é normal ({tk}); o que muda é o ticket médio ({tm}).",
        p_ambos="Mexem-se tanto os tickets ({tk}) como o ticket médio ({tm}).",
        c_normal="Os restaurantes comparáveis comportaram-se com normalidade, por isso é algo próprio deste restaurante.",
        c_mueven=("Os restaurantes comparáveis moveram-se {p} no mesmo período; "
                  "essa parte já está descontada, o valor é o próprio deste restaurante."),
        c_cal="Coincide com {c}{n}; o seu efeito habitual já está descontado.", c_sin="Não coincide com feriados, eventos nem campanhas.",
        c_cerca="Atenção: está colado a um feriado ou evento (possível efeito ponte).",
        r_mercado=("Não rever restaurante a restaurante. Procurar a causa comum: meteorologia, greves ou eventos, falha geral do "
                   "TPV ou das plataformas de delivery, ou um feriado/evento que falte no calendário."),
        r_vuelta="Sem ação. Fechar o acompanhamento do episódio anterior e anotar a causa, se for conhecida.",
        r_carga="Antes de mais, confirmar que não é uma falha no carregamento de dados ou um encerramento não registado",
        r_medio_cae="Rever promoções e cupões ativos, preços carregados no TPV e nas plataformas, e ruturas de stock de produtos de preço mais alto",
        r_medio_sube="Verificar se preços e promoções estão bem carregados; se estiver correto, identificar que produtos o explicam",
        r_delivery="Rever a disponibilidade nas plataformas (loja em pausa, horário, raio de entrega), tempos de preparação e avaliações",
        r_drive="Rever a faixa do drive (intercomunicador, TPV, acessos ou obras) e os tempos de serviço",
        r_todos="Confirmar se houve encerramento total ou parcial (avaria, pessoal, abastecimento)",
        r_entorno="Se não, olhar para o entorno: obras, acessos, abertura de concorrência, mudanças no centro comercial",
        r_sala="Rever o horário real de abertura, incidências na sala (quiosques, TPV, climatização) e mudanças no entorno",
        r_sube="Identificar a causa (evento local, encerramento de um concorrente, ação comercial) e garantir stock e turnos",
        r_replicar="Se for sustentado, avaliar se se pode replicar em restaurantes comparáveis",
        r_tend="Abrir acompanhamento semanal: a deriva é gradual e não se nota olhando dia a dia",
        r_puente="Verificar se é uma ponte não incluída no calendário",
    ),
    "it": dict(
        sujeto="{canal} di {rest}", cae="cala", sube="sale",
        t_dia="{suj}: {verbo} del {p} il {f}", t_vuelta="{suj}: torna verso il livello precedente dal {f}",
        t_cambio="{suj}: {verbo} del {p} {forma} dal {f}", gradual="in modo graduale", sostenida="in modo stabile",
        menos="in meno", mas="in più", un_dia="{dia} {f}", rango="tra il {f0} e il {f1} ({d} giorni)",
        e_dia="{suj} ha venduto {real} {cuando}, il {p} {mas} rispetto al solito per quei giorni ({esp}). Differenza: {imp}. ",
        varios="Riguarda più canali: {c}. ",
        e_mercado=("Il {f}, i {n} ristoranti di {zona} hanno venduto{donde} il {p} {mas} rispetto al solito ({imp} in totale)."
                   "{otros} È un movimento generale, non di un singolo locale: per questo è un solo avviso e non uno per ristorante."),
        m_donde=" in {canal}", m_otros=" Si vede anche in: {c}.",
        abierta="ed è ancora aperto", hasta="fino al {f}",
        e_vuelta=("Dal {f}, {suj} vende il {p} {mas} rispetto alle settimane precedenti. Corrisponde a un ritorno al suo livello "
                  "dopo un cambiamento precedente di segno opposto. Avviso informativo: conferma che l'episodio precedente è chiuso."),
        e_tend="{suj} sta {pg} vendite a poco a poco dal {f} ({d} giorni, {estado}): è già il {p} {pos} il suo livello precedente. ",
        perdiendo="perdendo", ganando="guadagnando", debajo="sotto", encima="sopra",
        e_nivel="Dal {f}, {suj} vende in modo stabile il {p} {pos} il suo livello precedente ({d} giorni, {estado}). ",
        acumula="Accumula {imp} rispetto all'atteso. ", proy="Se continua così, saranno circa {x} nelle prossime 4 settimane. ",
        p_tickets="Dipende dal numero di scontrini ({tk}); lo scontrino medio resta stabile ({tm}).",
        p_medio="Il numero di scontrini è normale ({tk}); cambia lo scontrino medio ({tm}).",
        p_ambos="Si muovono sia gli scontrini ({tk}) sia lo scontrino medio ({tm}).",
        c_normal="I ristoranti comparabili si sono comportati normalmente, quindi è qualcosa di specifico di questo locale.",
        c_mueven=("I ristoranti comparabili si sono mossi del {p} nello stesso periodo; "
                  "quella parte è già scontata, la cifra è quella propria di questo locale."),
        c_cal="Coincide con {c}{n}; il suo effetto abituale è già scontato.", c_sin="Non coincide con festivi, eventi o campagne.",
        c_cerca="Attenzione: è a ridosso di un festivo o evento (possibile effetto ponte).",
        r_mercado=("Non controllare locale per locale. Cercare la causa comune: meteo, scioperi o eventi, un problema generale "
                   "delle casse o delle piattaforme di delivery, o un festivo/evento mancante nel calendario."),
        r_vuelta="Nessuna azione. Chiudere il monitoraggio dell'episodio precedente e annotare la causa, se nota.",
        r_carga="Prima di tutto, verificare che non sia un errore di caricamento dei dati o una chiusura non registrata",
        r_medio_cae="Controllare promozioni e coupon attivi, prezzi caricati in cassa e sulle piattaforme, e rotture di stock dei prodotti più cari",
        r_medio_sube="Verificare che prezzi e promozioni siano caricati correttamente; se è tutto giusto, individuare quali prodotti lo spiegano",
        r_delivery="Controllare la disponibilità sulle piattaforme (negozio in pausa, orari, raggio di consegna), tempi di preparazione e recensioni",
        r_drive="Controllare la corsia drive (citofono, cassa, accessi o lavori) e i tempi di servizio",
        r_todos="Verificare se c'è stata una chiusura totale o parziale (guasto, personale, forniture)",
        r_entorno="Altrimenti, guardare il contesto: lavori, accessi, apertura di concorrenti, cambi nel centro commerciale",
        r_sala="Controllare l'orario reale di apertura, problemi in sala (totem, cassa, climatizzazione) e cambi nel contesto",
        r_sube="Individuare la causa (evento locale, chiusura di un concorrente, azione commerciale) e garantire scorte e turni",
        r_replicar="Se è stabile, valutare se si può replicare in locali comparabili",
        r_tend="Aprire un monitoraggio settimanale: la deriva è graduale e non si nota guardando giorno per giorno",
        r_puente="Verificare se è un ponte non incluso nel calendario",
    ),
    "en": dict(
        sujeto="{canal} at {rest}", cae="drops", sube="rises",
        t_dia="{suj}: {verbo} {p} on {f}", t_vuelta="{suj}: heading back to its previous level since {f}",
        t_cambio="{suj}: {verbo} {p} {forma} since {f}", gradual="gradually", sostenida="steadily",
        menos="less", mas="more", un_dia="on {dia} {f}", rango="between {f0} and {f1} ({d} days)",
        e_dia="{suj} sold {real} {cuando}, {p} {mas} than usual for those days ({esp}). Difference: {imp}. ",
        varios="Affects several channels: {c}. ",
        e_mercado=("On {f}, the {n} restaurants in {zona} sold{donde} {p} {mas} than usual ({imp} in total)."
                   "{otros} It's a market-wide movement, not one restaurant: that's why it is a single alert rather than one per restaurant."),
        m_donde=" through {canal}", m_otros=" Also seen in: {c}.",
        abierta="and still open", hasta="until {f}",
        e_vuelta=("Since {f}, {suj} has been selling {p} {mas} than in previous weeks. It fits a return to its level after an "
                  "earlier change in the opposite direction. Informational alert: it confirms the previous episode is over."),
        e_tend="{suj} has been {pg} sales little by little since {f} ({d} days, {estado}): it is already {p} {pos} its previous level. ",
        perdiendo="losing", ganando="gaining", debajo="below", encima="above",
        e_nivel="Since {f}, {suj} has been selling steadily {p} {pos} its previous level ({d} days, {estado}). ",
        acumula="Running total: {imp} against expected. ", proy="If it stays the same, that will be about {x} over the next 4 weeks. ",
        p_tickets="It comes from the number of tickets ({tk}); the average ticket holds steady ({tm}).",
        p_medio="The number of tickets is normal ({tk}); what changes is the average ticket ({tm}).",
        p_ambos="Both the number of tickets ({tk}) and the average ticket ({tm}) are moving.",
        c_normal="Comparable restaurants behaved normally, so this is specific to this restaurant.",
        c_mueven=("Comparable restaurants moved {p} over the same period; "
                  "that part is already taken out, the figure is this restaurant's own."),
        c_cal="It coincides with {c}{n}; its usual effect is already taken out.", c_sin="It does not coincide with holidays, events or campaigns.",
        c_cerca="Note: it is right next to a holiday or event (possible long-weekend effect).",
        r_mercado=("Don't review restaurant by restaurant. Look for the common cause: weather, strikes or events, a general POS "
                   "or delivery-platform incident, or a holiday/event missing from the calendar."),
        r_vuelta="No action. Close the follow-up of the previous episode and note the cause if it was known.",
        r_carga="First of all, confirm it isn't a data-loading failure or an unrecorded closure",
        r_medio_cae="Check active promotions and coupons, prices loaded in the POS and platforms, and stock-outs of higher-priced products",
        r_medio_sube="Check that prices and promotions are loaded correctly; if so, identify which products explain it",
        r_delivery="Check availability on the platforms (store paused, opening hours, delivery radius), preparation times and ratings",
        r_drive="Check the drive-thru lane (intercom, POS, access or roadworks) and service times",
        r_todos="Confirm whether there was a full or partial closure (breakdown, staff, supplies)",
        r_entorno="If not, look at the surroundings: roadworks, access, a competitor opening, changes in the shopping centre",
        r_sala="Check actual opening hours, dining-room incidents (kiosks, POS, air conditioning) and changes nearby",
        r_sube="Identify the cause (local event, a competitor closing, a commercial action) and secure stock and shifts",
        r_replicar="If it holds, consider whether it can be replicated in comparable restaurants",
        r_tend="Set up weekly follow-up: the drift is gradual and can't be seen day by day",
        r_puente="Check whether it is a long weekend missing from the calendar",
    ),
}


def _vacio(x) -> bool:
    return x is None or (isinstance(x, float) and math.isnan(x))


def eur(x: float, idioma: str = "es") -> str:
    if _vacio(x):
        return "n/d"
    if idioma == "en":
        return ("−" if x < 0 else "") + f"€{abs(x):,.0f}"
    return f"{x:,.0f}".replace(",", ".").replace("-", "−") + " €"


def pct(x: float, signo: bool = True, idioma: str = "es") -> str:
    if _vacio(x):
        return "n/d"
    x = 0.0 if round(x, 1) == 0 else x                      # sin «−0,0 %»
    s = f"{x:+.1f}" if signo else f"{abs(x):.1f}"
    if idioma == "en":
        return s.replace("-", "−") + "%"
    return s.replace(".", ",").replace("-", "−") + " %"


def fecha(f, idioma: str = "es") -> str:
    f = pd.Timestamp(f)
    return f"{f.day} {MESES[idioma][f.month - 1]} {f.year}"


def canal(c: str, idioma: str = "es") -> str:
    return CANALES.get(idioma, {}).get(c, c)


def _canales(txt: str, idioma: str) -> str:
    """«Delivery (−31 %), Para llevar (−18 %)» en el idioma pedido."""
    if idioma == "es" or not txt:
        return txt
    for es, otro in sorted(CANALES.get(idioma, {}).items(), key=lambda kv: -len(kv[0])):
        txt = txt.replace(es, otro)
    return txt.replace(" %", "%") if idioma == "en" else txt


def restaurante(a, idioma: str = "es") -> str:
    r = str(a["restaurante"])
    return MERCADO[idioma] + r[len("Mercado"):] if r.startswith("Mercado") else r


def _sujeto(a, idioma: str = "es") -> str:
    if a["tipo_alerta"] == "mercado" or a["canal"] == "Todos los canales":
        return restaurante(a, idioma)
    return T[idioma]["sujeto"].format(canal=canal(a["canal"], idioma), rest=a["restaurante"])


def _frase_palanca(a, idioma: str = "es") -> str:
    tk, tm = pct(a["tickets_pct"], idioma=idioma), pct(a["ticket_medio_pct"], idioma=idioma)
    clave = {"tickets": "p_tickets", "ticket_medio": "p_medio"}.get(a["palanca"], "p_ambos")
    return T[idioma][clave].format(tk=tk, tm=tm)


def _frase_contexto(a, idioma: str = "es") -> str:
    L, partes = T[idioma], []
    if a["tipo_alerta"] != "mercado":
        if abs(a["comparables_pct"]) < 3:
            partes.append(L["c_normal"])
        else:
            partes.append(L["c_mueven"].format(p=pct(a["comparables_pct"], idioma=idioma)))
    cal = [FLAGS[idioma][x] for x in str(a["calendario"]).split(", ") if x in FLAGS[idioma]]
    if cal:
        nombres = f" ({a['calendario_nombres']})" if a.get("calendario_nombres") else ""
        partes.append(L["c_cal"].format(c=", ".join(cal), n=nombres))
    elif a["dias"] <= 7:
        partes.append(L["c_sin"])
    if a.get("calendario_cerca"):
        partes.append(L["c_cerca"])
    return " ".join(partes)


def titulo(a, idioma: str = "es") -> str:
    L = T[idioma]
    verbo = L["cae"] if a["direccion"] == "caída" else L["sube"]
    f0 = fecha(a["fecha_inicio"], idioma)
    if a["tipo_alerta"] == "puntual":
        return L["t_dia"].format(suj=_sujeto(a, idioma), verbo=verbo, p=pct(a["desviacion_pct"], False, idioma), f=f0)
    if a["tipo_alerta"] == "mercado":
        donde = "" if a["canal"] == "Todos los canales" else f" ({canal(a['canal'], idioma)})"
        return L["t_dia"].format(suj=restaurante(a, idioma) + donde, verbo=verbo, p=pct(a["desviacion_pct"], False, idioma), f=f0)
    if a["tipo_alerta"] == "recuperacion":
        return L["t_vuelta"].format(suj=_sujeto(a, idioma), f=f0)
    forma = L["gradual"] if a["tipo_alerta"] == "cambio_tendencia" else L["sostenida"]
    return L["t_cambio"].format(suj=_sujeto(a, idioma), verbo=verbo, p=pct(a["desviacion_actual_pct"], False, idioma), forma=forma, f=f0)


def _dia_semana(a, idioma: str) -> str:
    d = str(a.get("dia_semana") or "")
    return DIAS[idioma][DIAS["es"].index(d)] if d in DIAS["es"] else d


def explicar(a, idioma: str = "es") -> str:
    L, t = T[idioma], a["tipo_alerta"]
    mas = L["menos"] if a["direccion"] == "caída" else L["mas"]
    f0, suj = fecha(a["fecha_inicio"], idioma), _sujeto(a, idioma)
    afectados = _canales(a.get("canales_afectados") or "", idioma)
    if t == "puntual":
        cuando = (L["un_dia"].format(dia=_dia_semana(a, idioma), f=f0) if a["dias"] == 1
                  else L["rango"].format(f0=f0, f1=fecha(a["fecha_fin"], idioma), d=a["dias"]))
        # La frase habla de lo vendido: su porcentaje es el de ventas, aunque la alerta la mande la de tickets
        p_ventas = (a["real_eur"] / a["esperado_eur"] - 1) * 100 if a["esperado_eur"] else a["desviacion_pct"]
        txt = L["e_dia"].format(suj=suj, real=eur(a["real_eur"], idioma), cuando=cuando, p=pct(p_ventas, False, idioma),
                                mas=mas, esp=eur(a["esperado_eur"], idioma), imp=eur(a["impacto_eur"], idioma))
        if afectados:
            txt += L["varios"].format(c=afectados)
        return txt + _frase_palanca(a, idioma) + " " + _frase_contexto(a, idioma)
    if t == "mercado":
        donde = "" if a["canal"] == "Todos los canales" else L["m_donde"].format(canal=canal(a["canal"], idioma))
        otros = L["m_otros"].format(c=afectados) if afectados else ""
        return L["e_mercado"].format(f=f0, n=a["n_restaurantes"], zona=a["restaurante"].replace("Mercado ", ""), donde=donde,
                                     p=pct(a["desviacion_pct"], False, idioma), mas=mas, imp=eur(a["impacto_eur"], idioma), otros=otros)
    estado = L["abierta"] if a["estado"] == "abierta" else L["hasta"].format(f=fecha(a["fecha_fin"], idioma))
    p = pct(a["desviacion_actual_pct"], False, idioma)
    if t == "recuperacion":
        return L["e_vuelta"].format(f=f0, suj=suj, p=p, mas=mas)
    pos = L["debajo"] if a["direccion"] == "caída" else L["encima"]
    if t == "cambio_tendencia":
        pg = L["perdiendo"] if a["direccion"] == "caída" else L["ganando"]
        cab = L["e_tend"].format(suj=suj, pg=pg, f=f0, d=a["dias"], estado=estado, p=p, pos=pos)
    else:
        cab = L["e_nivel"].format(f=f0, suj=suj, p=p, pos=pos, d=a["dias"], estado=estado)
    cab += L["acumula"].format(imp=eur(a["impacto_eur"], idioma))
    proy = a.get("impacto_proyectado_4s_eur")
    if not _vacio(proy):
        cab += L["proy"].format(x=eur(proy, idioma))
    if afectados:
        cab += L["varios"].format(c=afectados)
    return cab + _frase_palanca(a, idioma) + " " + _frase_contexto(a, idioma)


def recomendar(a, idioma: str = "es") -> str:
    L = T[idioma]
    t, caida, c, palanca = a["tipo_alerta"], a["direccion"] == "caída", a["canal"], a["palanca"]
    pasos = []
    if t == "mercado":
        return L["r_mercado"]
    if t == "recuperacion":
        return L["r_vuelta"]
    if caida and a["real_eur"] <= 0.15 * max(a["esperado_eur"], 1):
        pasos.append(L["r_carga"])
    if palanca == "ticket_medio":
        pasos.append(L["r_medio_cae"] if caida else L["r_medio_sube"])
    elif caida:
        if c in ("Domicilio", "Delivery"):
            pasos.append(L["r_delivery"])
        elif c in ("Autoking", "Drive"):
            pasos.append(L["r_drive"])
        elif c == "Todos los canales":
            pasos.append(L["r_todos"])
            if t != "puntual":
                pasos.append(L["r_entorno"])
        else:
            pasos.append(L["r_sala"])
    else:
        pasos.append(L["r_sube"])
        if t != "puntual":
            pasos.append(L["r_replicar"])
    if t == "cambio_tendencia":
        pasos.append(L["r_tend"])
    if a.get("calendario_cerca"):
        pasos.append(L["r_puente"])
    return ". ".join(pasos) + "."


def ficha(a) -> dict:
    """Hechos verificados de una alerta: lo único que la IA generativa puede usar."""
    campos = ["alerta_id", "restaurante", "marca", "pais", "provincia", "zona", "tipologia", "canal", "tipo_alerta",
              "direccion", "fecha_inicio", "fecha_fin", "dias", "estado", "real_eur", "esperado_eur", "desviacion_pct",
              "impacto_eur", "desviacion_actual_pct", "impacto_proyectado_4s_eur", "palanca", "tickets_pct",
              "ticket_medio_pct", "comparables_pct", "calendario", "calendario_cerca", "calendario_nombres",
              "canales_afectados", "prioridad", "score", "confianza", "confianza_motivo", "alertas_previas_12m"]
    out = {}
    for c in campos:
        v = a.get(c) if hasattr(a, "get") else a[c]
        if isinstance(v, pd.Timestamp):
            v = v.strftime("%Y-%m-%d")
        elif isinstance(v, float) and math.isnan(v):
            v = None
        elif hasattr(v, "item"):
            v = v.item()
        out[c] = v
    out["tipo_alerta_negocio"] = TIPO_NEGOCIO.get(out["tipo_alerta"], out["tipo_alerta"])
    return out


def anotar(alertas: pd.DataFrame) -> pd.DataFrame:
    """Añade tipo de negocio, título, explicación y recomendación a la tabla de alertas, en los cuatro idiomas."""
    if alertas.empty:
        return alertas
    al = alertas.copy()
    regs = al.to_dict("records")
    al["tipo_negocio"] = al.tipo_alerta.map(TIPO_NEGOCIO)
    al["titulo"] = [titulo(r) for r in regs]
    al["explicacion"] = [explicar(r) for r in regs]
    al["recomendacion"] = [recomendar(r) for r in regs]
    for idioma in IDIOMAS[1:]:
        al[f"titulo_{idioma}"] = [titulo(r, idioma) for r in regs]
        al[f"explicacion_{idioma}"] = [explicar(r, idioma) for r in regs]
        al[f"recomendacion_{idioma}"] = [recomendar(r, idioma) for r in regs]
    return al


CAMPOS_IDIOMA = [f"{c}_{i}" for i in IDIOMAS[1:] for c in ("titulo", "explicacion", "recomendacion")]


# ---------------------------------------------------------------------------------------------------------------
# Alertas diarias del reto (una fila por restaurante · canal · día)
#
# Cuatro partes en cada alerta: qué pasó (canal, día y sentido), cuánto (desviación en %), frente a qué
# (lo esperado en €) y cuánto supone (impacto en €). La recomendación siempre es una hipótesis: «Conviene revisar…».
# Todas las cifras salen de columnas de la alerta: aquí solo se les da formato, no se recalculan.
# ---------------------------------------------------------------------------------------------------------------
CANAL_DIARIO = {"sala": "la sala", "domicilio": "el reparto a domicilio", "autoking": "el autoking"}
CANAL_CORTO = {"sala": "sala", "domicilio": "domicilio", "autoking": "autoking"}

REC_CANAL = {
    ("caida", "domicilio"): "Conviene revisar si la tienda estuvo pausada o con menos horario en las plataformas de "
                            "reparto, si se redujo el radio de reparto y cómo fueron los tiempos de preparación y entrega.",
    ("caida", "autoking"): "Conviene revisar si el carril funcionó con normalidad (interfono, accesos u obras), si hubo "
                           "incidencias en la caja y cómo fueron los tiempos de servicio.",
    ("caida", "sala"): "Conviene revisar si la sala abrió en su horario, si hubo menos aforo disponible (zonas cerradas, "
                       "terraza o averías) y si faltó personal en algún turno.",
    ("subida", "domicilio"): "Conviene revisar si hubo una promoción en las plataformas de reparto o un competidor cerrado "
                             "en la zona, y asegurar repartidores y existencias si se repite.",
    ("subida", "autoking"): "Conviene revisar si hubo un evento o más tráfico en la zona, y asegurar personal en el carril "
                            "y en la caja si se repite.",
    ("subida", "sala"): "Conviene revisar si hubo un evento cercano, un grupo grande o una acción comercial, y asegurar "
                        "aforo, personal y existencias si se repite.",
}
REC_MEDIO = {
    "caida": "Conviene revisar los precios cargados en caja y en las plataformas, las promociones activas y si faltó "
             "alguno de los productos más caros.",
    "subida": "Conviene revisar que precios y promociones estén bien cargados y qué productos explican el ticket más alto.",
}
REC_CARGA = "Conviene comprobar primero que el local abrió con normalidad y que las ventas se cargaron bien."


def _v(f, campo, defecto=None):
    v = f.get(campo, defecto)
    return defecto if _vacio(v) or (isinstance(v, str) and not v.strip()) else v


def numero(x: float, decimales: int = 0) -> str:
    """Cifra en formato español: 1.234 o 1.234,5."""
    if _vacio(x):
        return "n/d"
    s = f"{abs(float(x)):,.{decimales}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return ("−" if float(x) < 0 else "") + s


def numero_es(txt: str) -> str:
    """Pasa a formato español las cifras con punto decimal de un texto ya escrito («12.5 %» → «12,5 %»)."""
    return re.sub(r"(\d)\.(\d)", r"\1,\2", txt)


def _lugar(nombre: str) -> str:
    from .reto_web import _nombre_prov          # import diferido: reto_web importa este módulo
    return _nombre_prov(nombre) if nombre else ""


def _cuando(f) -> str:
    d = pd.Timestamp(f["fecha"])
    return f"el {DIAS['es'][d.dayofweek]} {fecha(d)}"


def _cifra_principal(f) -> str:
    """«vendió un 45,1 % menos de lo esperado (678 € frente a 1.234 €)», o lo mismo con tickets."""
    mas = "menos" if f["tipo"] == "caida" else "más"
    p = pct(abs(f["desviacion_pct"]), False)
    if f.get("metrica") == "tickets":
        return (f"registró un {p} {mas} de tickets de lo esperado ({numero(f['tickets'])} frente a "
                f"{numero(f['tickets_esperados'])}) y vendió {eur(f['ventas'])} frente a {eur(f['ventas_esperadas'])} "
                "esperados")
    extra = ""
    if f.get("metrica") == "ventas_y_tickets" and _v(f, "tickets_pct") is not None:
        extra = f", con un {pct(abs(f['tickets_pct']), False)} {mas} de tickets"
    return f"vendió un {p} {mas} de lo esperado ({eur(f['ventas'])} frente a {eur(f['ventas_esperadas'])}{extra})"


def breve_diaria(f) -> str:
    """Una frase para la lista y para anomalias.csv: canal, día, desviación, lo esperado y el impacto."""
    c = CANAL_DIARIO.get(f["canal"], f["canal"])
    return f"{c[0].upper() + c[1:]} {_cifra_principal(f)} {_cuando(f)}. Impacto estimado: {eur(f['impacto_estimado_eur'])}."


def recomendacion_diaria(f) -> str:
    """Qué conviene revisar, según el canal, el sentido y lo que cambia (tickets o ticket medio)."""
    caida = f["tipo"] == "caida"
    pasos = []
    if caida and _v(f, "ventas") is not None and f["ventas"] <= 0.15 * max(float(f["ventas_esperadas"]), 1.0):
        pasos.append(REC_CARGA)
    if _v(f, "palanca") == "ticket_medio" and f.get("metrica") != "tickets":
        pasos.append(REC_MEDIO[f["tipo"]])
    else:
        pasos.append(REC_CANAL[(f["tipo"], f["canal"])])
    if _v(f, "otros_canales"):
        pasos.append("Como ese día también hay alerta en otros canales del local, conviene empezar por lo común a todo "
                     "el restaurante: apertura, personal y suministro.")
    comp = _v(f, "comparables_pct")
    if comp is not None and abs(comp) >= 10 and (comp < 0) == caida:
        pasos.append("Los restaurantes de su comunidad también se movieron en el mismo sentido: conviene descartar "
                     "antes una causa de la zona (tiempo, obras o un evento).")
    if _v(f, "calendario"):
        pasos.append(f"Conviene comprobar si el {f['calendario'].split(', ')[0]} explica parte del cambio.")
    ctx = _v(f, "contexto", "")
    if ctx.startswith("Ya venía bajando"):
        pasos.append("Como ya venía bajando, conviene seguirlo semana a semana.")
    elif ctx.startswith("Ya venía subiendo"):
        pasos.append("Como ya venía subiendo, conviene comprobar si es un nivel nuevo.")
    return " ".join(pasos)


def detalle_diario(f, semanas: int = 8) -> str:
    """Explicación ampliada para el detalle: qué pasó, tickets o ticket medio, de dónde sale lo esperado, calendario,
    movimiento de la red, comparables y otros canales. Un apartado por línea."""
    c, corto = CANAL_DIARIO.get(f["canal"], f["canal"]), CANAL_CORTO.get(f["canal"], f["canal"])
    dia = DIAS["es"][pd.Timestamp(f["fecha"]).dayofweek]
    dias = dia + "s" if dia in ("sábado", "domingo") else dia             # «los martes», «los sábados»
    caida = f["tipo"] == "caida"
    cuando = _cuando(f)
    partes = [f"{cuando[0].upper() + cuando[1:]}, {c} de {f['restaurante_id']} {_cifra_principal(f)}. "
              f"Diferencia: {eur(f['impacto_estimado_eur'])}."]

    tk, tm = _v(f, "tickets_pct"), _v(f, "ticket_medio_pct")
    if tk is not None and tm is not None:
        palanca = _v(f, "palanca", "ambos")
        if palanca == "tickets" and abs(tm) >= 15:          # el otro también se mueve: no decir «se mantiene»
            partes.append(f"Viene sobre todo del número de tickets ({pct(tk)}); el ticket medio también cambia ({pct(tm)}).")
        elif palanca == "ticket_medio" and abs(tk) >= 15:
            partes.append(f"Viene sobre todo del ticket medio ({pct(tm)}); el número de tickets también cambia ({pct(tk)}).")
        else:
            partes.append(_frase_palanca({"tickets_pct": tk, "ticket_medio_pct": tm, "palanca": palanca}))

    ref = (f"Lo esperado sale de lo que vendió este local en {corto} los {dias} de las {semanas} semanas anteriores "
           "(el valor central, para que un día raro no lo mueva)")
    cad = _v(f, "cadena_pct")
    if cad is not None:
        ref += f", ajustado por cómo se movió ese día toda la cadena en {corto} ({pct(cad)})"
    partes.append(ref + ".")

    prov = _lugar(_v(f, "provincia", ""))
    cal = f"No era festivo, víspera ni fecha especial{' en ' + prov if prov else ''}."
    if _v(f, "calendario"):
        cal += f" Ojo: coincide con {f['calendario']}, que puede explicar parte del cambio."
    partes.append(cal)

    com = _lugar(_v(f, "comunidad", ""))
    if com:
        n, total = int(_v(f, "red_misma_direccion", 1)), int(_v(f, "red_comunidad", 0))
        sentido = "una caída" if caida else "una subida"
        red = (f"Ningún otro restaurante de {com} tuvo {sentido} parecida ese día: no es un movimiento de la zona."
               if n <= 1 else f"Ese día, {n} de los {total} restaurantes de {com} tuvieron {sentido} parecida.")
        comp = _v(f, "comparables_pct")
        if comp is not None:
            red += (f" Los {numero(_v(f, 'comparables_n', 0))} restaurantes comparables de {com} con {corto} se "
                    f"movieron un {pct(comp)} frente a lo esperado")
            red += ("; lo de este local es propio." if abs(comp) < 5 or (comp < 0) != caida
                    else "; parte del cambio puede venir de la zona.")
        partes.append(red)
    else:
        partes.append("No hay restaurantes comparables con los que contrastarlo: falta la comunidad del local.")

    otros = _v(f, "otros_canales", "")
    partes.append(f"Ese día también hay alerta en otros canales del local: {otros}." if otros
                  else "Los demás canales del local no tienen alerta ese día.")
    ctx = _v(f, "contexto", "")
    if ctx:
        partes.append(numero_es(ctx) + ".")
    return "\n".join(partes)


def anotar_diarias(df: pd.DataFrame, semanas: int = 8) -> pd.DataFrame:
    """Añade explicacion (breve), recomendacion y detalle (ampliada) a las alertas diarias."""
    out = df.copy()
    if out.empty:
        return out.assign(explicacion=pd.Series(dtype=str), recomendacion=pd.Series(dtype=str),
                          detalle=pd.Series(dtype=str))
    regs = out.to_dict("records")
    out["explicacion"] = [breve_diaria(r) for r in regs]
    out["recomendacion"] = [recomendacion_diaria(r) for r in regs]
    out["detalle"] = [detalle_diario(r, semanas) for r in regs]
    return out
