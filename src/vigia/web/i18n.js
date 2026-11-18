/* ============================================================ Vigía · idiomas (es, pt, it, en)
   La interfaz se escribe en español y esta capa la traduce al pintarse: un diccionario de textos exactos
   y unos patrones para las frases con datos. Los textos de cada alerta (título, explicación, recomendación)
   llegan ya traducidos desde Python (explain.py); aquí solo se elige la columna del idioma.
   Lo que no esté en el diccionario se queda en español: nunca se rompe nada, como mucho queda sin traducir. */
let IDI = 'es';
const IDIOMAS = [['es', 'Español'], ['pt', 'Português'], ['it', 'Italiano'], ['en', 'English']];
const FECHAS_I18N = {
  es: { mes: ['ene', 'feb', 'mar', 'abr', 'may', 'jun', 'jul', 'ago', 'sep', 'oct', 'nov', 'dic'], mesl: ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'], dsem: ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'], ini: ['L', 'M', 'X', 'J', 'V', 'S', 'D'], de: 'de ' },
  pt: { mes: ['jan', 'fev', 'mar', 'abr', 'mai', 'jun', 'jul', 'ago', 'set', 'out', 'nov', 'dez'], mesl: ['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'], dsem: ['domingo', 'segunda', 'terça', 'quarta', 'quinta', 'sexta', 'sábado'], ini: ['S', 'T', 'Q', 'Q', 'S', 'S', 'D'], de: 'de ' },
  it: { mes: ['gen', 'feb', 'mar', 'apr', 'mag', 'giu', 'lug', 'ago', 'set', 'ott', 'nov', 'dic'], mesl: ['gennaio', 'febbraio', 'marzo', 'aprile', 'maggio', 'giugno', 'luglio', 'agosto', 'settembre', 'ottobre', 'novembre', 'dicembre'], dsem: ['domenica', 'lunedì', 'martedì', 'mercoledì', 'giovedì', 'venerdì', 'sabato'], ini: ['L', 'M', 'M', 'G', 'V', 'S', 'D'], de: '' },
  en: { mes: ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'], mesl: ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'], dsem: ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'], ini: ['M', 'T', 'W', 'T', 'F', 'S', 'S'], de: '' },
};

/* [español, português, italiano, english] */
const DICC = [
  // navegación y estructura
  ['Hoy', 'Hoje', 'Oggi', 'Today'], ['Alertas', 'Alertas', 'Avvisi', 'Alerts'], ['La red', 'A rede', 'La rete', 'The network'], ['Tareas', 'Tarefas', 'Attività', 'Tasks'],
  ['Ajustes y ayuda', 'Definições e ajuda', 'Impostazioni e aiuto', 'Settings and help'], ['Ajustes', 'Definições', 'Impostazioni', 'Settings'],
  ['Tema oscuro', 'Tema escuro', 'Tema scuro', 'Dark theme'], ['Tema claro', 'Tema claro', 'Tema chiaro', 'Light theme'], ['Secciones', 'Secções', 'Sezioni', 'Sections'],
  ['Vigía · Hoy', 'Vigía · Hoje', 'Vigía · Oggi', 'Vigía · Today'], ['Vigía', 'Vigía', 'Vigía', 'Vigía'],
  ['Radar de ventas', 'Radar de vendas', 'Radar delle vendite', 'Sales radar'], ['Saltar', 'Saltar', 'Salta', 'Skip'],
  ['Abrir', 'Abrir', 'Apri', 'Open'], ['Cerrar', 'Fechar', 'Chiudi', 'Close'], ['Copiar', 'Copiar', 'Copia', 'Copy'], ['Enviar', 'Enviar', 'Invia', 'Send'],
  ['Buscar', 'Pesquisar', 'Cerca', 'Search'], ['Buscar alertas', 'Pesquisar alertas', 'Cerca avvisi', 'Search alerts'], ['Filtros', 'Filtros', 'Filtri', 'Filters'],
  ['Restablecer', 'Repor', 'Ripristina', 'Reset'], ['Total', 'Total', 'Totale', 'Total'], ['Abrir la red', 'Abrir a rede', 'Apri la rete', 'Open the network'],
  ['Ir a tareas', 'Ir para tarefas', 'Vai alle attività', 'Go to tasks'], ['Ver todo el detalle', 'Ver todo o detalhe', 'Vedi tutti i dettagli', 'See full detail'],
  ['Plegar todo', 'Recolher tudo', 'Comprimi tutto', 'Collapse all'], ['Desplegar todo', 'Expandir tudo', 'Espandi tutto', 'Expand all'],
  ['Apartados', 'Secções', 'Sezioni', 'Sections'], ['Secciones de la alerta', 'Secções do alerta', "Sezioni dell'avviso", 'Alert sections'], ['Detalle de la alerta', 'Detalhe do alerta', "Dettaglio dell'avviso", 'Alert detail'],
  // portada
  ['Buenos días.', 'Bom dia.', 'Buongiorno.', 'Good morning.'], ['Briefing de hoy', 'Briefing de hoje', 'Briefing di oggi', "Today's briefing"], ['Empezar el briefing', 'Começar o briefing', 'Inizia il briefing', 'Start the briefing'],
  ['Resumen del briefing', 'Resumo do briefing', 'Riepilogo del briefing', 'Briefing summary'], ['Preparado por la IA', 'Preparado pela IA', "Preparato dall'IA", 'Prepared by the AI'],
  ['Hoy en cifras', 'Hoje em números', 'Oggi in cifre', 'Today in numbers'], ['alertas abiertas', 'alertas abertos', 'avvisi aperti', 'open alerts'], ['acumulados en caídas', 'acumulados em quedas', 'accumulati nei cali', 'accumulated in drops'],
  ['frente a lo habitual', 'face ao habitual', 'rispetto al solito', 'vs usual'], ['la red en 4 semanas', 'a rede em 4 semanas', 'la rete in 4 settimane', 'the network over 4 weeks'],
  ['F1 del detector', 'F1 do detetor', 'F1 del rilevatore', 'Detector F1'], ['Carta anterior', 'Carta anterior', 'Carta precedente', 'Previous card'], ['Siguiente carta', 'Carta seguinte', 'Carta successiva', 'Next card'],
  ['Volver a la primera', 'Voltar à primeira', 'Torna alla prima', 'Back to the first'], ['La bandeja está al día.', 'A caixa está em dia.', 'La casella è in ordine.', 'Your inbox is up to date.'],
  ['Si aceptas el plan de alguna, sus pasos irán a la bandeja de tareas.', 'Se aceitar o plano de algum, os seus passos irão para a caixa de tarefas.', 'Se accetti il piano di uno, i suoi passi andranno nella casella delle attività.', 'If you accept the plan for one, its steps go to the task inbox.'],
  ['¿Y si no hacemos nada?', 'E se não fizermos nada?', 'E se non facciamo nulla?', 'What if we do nothing?'], ['Semanas sin actuar', 'Semanas sem agir', 'Settimane senza intervenire', 'Weeks without acting'],
  ['ya perdidos', 'já perdidos', 'già persi', 'already lost'], ['más, sobre los', 'mais, sobre os', 'in più, oltre ai', 'more, on top of the'], ['más a sumar', 'mais a somar', 'in più da sommare', 'more to add'],
  ['Semana a semana', 'Semana a semana', 'Settimana per settimana', 'Week by week'], ['Ventas de toda la red por semana frente a lo habitual', 'Vendas de toda a rede por semana face ao habitual', "Vendite dell'intera rete per settimana rispetto al solito", 'Whole-network sales by week vs usual'],
  ['Tu bandeja de tareas', 'A sua caixa de tarefas', 'La tua casella delle attività', 'Your task inbox'], ['Sin tareas todavía', 'Ainda sem tarefas', 'Ancora nessuna attività', 'No tasks yet'], ['tareas', 'tarefas', 'attività', 'tasks'],
  ['planes aceptados', 'planos aceites', 'piani accettati', 'accepted plans'], ['Has repasado las 4 alertas abiertas.', 'Reviu os 4 alertas abertos.', 'Hai rivisto i 4 avvisi aperti.', "You've gone through the 4 open alerts."],
  ['Aún no hay tareas. Acepta el plan de la IA en el briefing y sus pasos aparecerán aquí.', 'Ainda não há tarefas. Aceite o plano da IA no briefing e os seus passos aparecerão aqui.', "Non ci sono ancora attività. Accetta il piano dell'IA nel briefing e i suoi passi compariranno qui.", 'No tasks yet. Accept the AI plan in the briefing and its steps will appear here.'],
  ['sintéticos', 'sintéticos', 'sintetici', 'synthetic'], ['Datos sintéticos', 'Dados sintéticos', 'Dati sintetici', 'Synthetic data'], ['últimas 4', 'últimas 4', 'ultime 4', 'last 4'], ['ninguna', 'nenhum', 'nessuno', 'none'], ['ninguno', 'nenhum', 'nessuno', 'none'],
  // mapa y red
  ['De lo general a lo concreto: país → región → local. Nada se pierde; solo se pliega.', 'Do geral ao concreto: país → região → restaurante. Nada se perde; apenas se recolhe.', 'Dal generale al particolare: paese → regione → locale. Non si perde nulla; si richiude soltanto.', 'From general to specific: country → region → restaurant. Nothing is lost; it just folds away.'],
  ['Mapa de la red', 'Mapa da rede', 'Mappa della rete', 'Network map'], ['Mapa de la red por regiones', 'Mapa da rede por regiões', 'Mappa della rete per regioni', 'Network map by region'],
  ['cae', 'cai', 'cala', 'drops'], ['sube', 'sobe', 'sale', 'rises'], ['alerta abierta', 'alerta aberto', 'avviso aperto', 'open alert'], ['Alerta abierta', 'Alerta aberto', 'Avviso aperto', 'Open alert'],
  ['tamaño = nº de locales', 'tamanho = n.º de restaurantes', 'dimensione = n. di locali', 'size = no. of restaurants'], ['Pulsa para acercarte', 'Toque para aproximar', 'Tocca per avvicinarti', 'Tap to zoom in'],
  ['Las regiones que laten tienen alertas abiertas. Pulsa una para acercarte.', 'As regiões que pulsam têm alertas abertos. Toque numa para aproximar.', 'Le regioni che pulsano hanno avvisi aperti. Toccane una per avvicinarti.', 'Pulsing regions have open alerts. Tap one to zoom in.'],
  ['Por marca', 'Por marca', 'Per marchio', 'By brand'], ['Ventas de las últimas 4 semanas frente a lo habitual', 'Vendas das últimas 4 semanas face ao habitual', 'Vendite delle ultime 4 settimane rispetto al solito', 'Sales over the last 4 weeks vs usual'],
  ['sin alertas', 'sem alertas', 'senza avvisi', 'no alerts'], ['sin alertas abiertas', 'sem alertas abertos', 'senza avvisi aperti', 'no open alerts'], ['sin ninguna alerta', 'sem nenhum alerta', 'senza alcun avviso', 'with no alerts'], ['sin dato', 'sem dados', 'nessun dato', 'no data'],
  ['Abiertas', 'Abertos', 'Aperti', 'Open'], ['Abiertas hoy', 'Abertos hoje', 'Aperti oggi', 'Open today'], ['Abiertas ese día', 'Abertos nesse dia', 'Aperti quel giorno', 'Open that day'], ['Cerradas', 'Fechados', 'Chiusi', 'Closed'],
  ['Ninguna alerta abierta', 'Nenhum alerta aberto', 'Nessun avviso aperto', 'No open alerts'], ['Nada abierto ese día.', 'Nada aberto nesse dia.', 'Niente di aperto quel giorno.', 'Nothing open that day.'],
  ['Semana a semana, por niveles', 'Semana a semana, por níveis', 'Settimana per settimana, per livelli', 'Week by week, by level'], ['pulsa un país o una región para desplegarla', 'toque num país ou região para a expandir', 'tocca un paese o una regione per espanderla', 'tap a country or region to expand it'],
  ['Pulso por país', 'Pulso por país', 'Polso per paese', 'Pulse by country'], ['despliega un país para ver sus regiones', 'expanda um país para ver as suas regiões', 'espandi un paese per vedere le sue regioni', 'expand a country to see its regions'],
  ['País · región · local', 'País · região · restaurante', 'Paese · regione · locale', 'Country · region · restaurant'], ['País', 'País', 'Paese', 'Country'], ['4 sem.', '4 sem.', '4 sett.', '4 wk'], ['Toda la red', 'Toda a rede', "Tutta la rete", 'Whole network'], ['Toda la red (mercado)', 'Toda a rede (mercado)', 'Tutta la rete (mercato)', 'Whole network (market)'],
  ['Rebobinar día a día', 'Rebobinar dia a dia', 'Riavvolgi giorno per giorno', 'Rewind day by day'], ['Pausa', 'Pausa', 'Pausa', 'Pause'], ['Día que se muestra', 'Dia mostrado', 'Giorno mostrato', 'Day shown'], ['Velocidad', 'Velocidade', 'Velocità', 'Speed'],
  ['Velocidad: cambia entre ×1, ×2 y ×4', 'Velocidade: alterna entre ×1, ×2 e ×4', 'Velocità: alterna tra ×1, ×2 e ×4', 'Speed: switch between ×1, ×2 and ×4'],
  ['Día anterior (con Mayús, semana anterior)', 'Dia anterior (com Shift, semana anterior)', 'Giorno precedente (con Maiusc, settimana precedente)', 'Previous day (with Shift, previous week)'], ['Día anterior · Mayús: semana', 'Dia anterior · Shift: semana', 'Giorno precedente · Maiusc: settimana', 'Previous day · Shift: week'],
  ['Día siguiente (con Mayús, semana siguiente)', 'Dia seguinte (com Shift, semana seguinte)', 'Giorno successivo (con Maiusc, settimana successiva)', 'Next day (with Shift, next week)'], ['Día siguiente · Mayús: semana', 'Dia seguinte · Shift: semana', 'Giorno successivo · Maiusc: settimana', 'Next day · Shift: week'],
  ['Elegir una fecha', 'Escolher uma data', 'Scegli una data', 'Pick a date'], ['Mes anterior', 'Mês anterior', 'Mese precedente', 'Previous month'], ['Mes siguiente', 'Mês seguinte', 'Mese successivo', 'Next month'],
  // alertas y filtros
  ['Abierta', 'Aberto', 'Aperto', 'Open'], ['Cerrada', 'Fechado', 'Chiuso', 'Closed'], ['Confianza alta', 'Confiança alta', 'Fiducia alta', 'High confidence'], ['Confianza media', 'Confiança média', 'Fiducia media', 'Medium confidence'], ['Confianza baja', 'Confiança baixa', 'Fiducia bassa', 'Low confidence'],
  ['Plan en marcha', 'Plano em curso', 'Piano avviato', 'Plan under way'], ['Plan aceptado', 'Plano aceite', 'Piano accettato', 'Plan accepted'], ['Estado', 'Estado', 'Stato', 'Status'], ['Marca', 'Marca', 'Marchio', 'Brand'], ['Canal', 'Canal', 'Canale', 'Channel'],
  ['Dirección', 'Direção', 'Direzione', 'Direction'], ['Tipo', 'Tipo', 'Tipo', 'Type'], ['Prioridad', 'Prioridade', 'Priorità', 'Priority'], ['Caen', 'Caem', 'In calo', 'Dropping'], ['Suben', 'Sobem', 'In crescita', 'Rising'], ['Limpiar', 'Limpar', 'Pulisci', 'Clear'],
  ['Cambio de nivel', 'Mudança de nível', 'Cambio di livello', 'Level shift'], ['Cambio de tendencia', 'Mudança de tendência', 'Cambio di tendenza', 'Trend change'], ['Día atípico', 'Dia atípico', 'Giorno anomalo', 'Unusual day'],
  ['Movimiento de mercado', 'Movimento de mercado', 'Movimento di mercato', 'Market movement'], ['Vuelta a la normalidad', 'Regresso à normalidade', 'Ritorno alla normalità', 'Back to normal'], ['Recuperación', 'Recuperação', 'Ripresa', 'Recovery'],
  ['Todos los canales', 'Todos os canais', 'Tutti i canali', 'All channels'], ['Sala', 'Sala', 'Sala', 'Dine-in'], ['Para llevar', 'Para levar', 'Da asporto', 'Takeaway'], ['Drive', 'Drive', 'Drive', 'Drive-thru'], ['Delivery', 'Delivery', 'Delivery', 'Delivery'],
  ['España', 'Espanha', 'Spagna', 'Spain'], ['Portugal', 'Portugal', 'Portogallo', 'Portugal'], ['Italia', 'Itália', 'Italia', 'Italy'],
  ['que caen', 'que caem', 'in calo', 'dropping'], ['que suben', 'que sobem', 'in crescita', 'rising'], ['abiertas', 'abertos', 'aperti', 'open'], ['cerradas', 'fechados', 'chiusi', 'closed'],
  ['cambio de tendencia', 'mudança de tendência', 'cambio di tendenza', 'trend change'], ['cambio de nivel', 'mudança de nível', 'cambio di livello', 'level shift'], ['prioridad alta', 'prioridade alta', 'priorità alta', 'high priority'],
  ['prioridad media', 'prioridade média', 'priorità media', 'medium priority'], ['prioridad baja', 'prioridade baixa', 'priorità bassa', 'low priority'],
  ['Ninguna alerta con esos filtros.', 'Nenhum alerta com esses filtros.', 'Nessun avviso con questi filtri.', 'No alerts match those filters.'], ['Prueba a quitar alguno o escribe otra cosa.', 'Experimente retirar algum ou escreva outra coisa.', "Prova a toglierne qualcuno o scrivi qualcos'altro.", 'Try removing one or typing something else.'],
  // detalle de la alerta
  ['Resumen', 'Resumo', 'Riepilogo', 'Summary'], ['Ventas', 'Vendas', 'Vendite', 'Sales'], ['Qué hacer', 'O que fazer', 'Cosa fare', 'What to do'], ['Por qué no es ruido', 'Porque não é ruído', 'Perché non è rumore', "Why it isn't noise"],
  ['Impacto', 'Impacto', 'Impatto', 'Impact'], ['Pregunta', 'Pergunta', 'Domanda', 'Question'], ['Fuentes', 'Fontes', 'Fonti', 'Sources'],
  ['Qué pasa, en una frase y cuatro cifras', 'O que se passa, numa frase e quatro números', 'Cosa succede, in una frase e quattro cifre', "What's happening, in one sentence and four figures"],
  ['Las ventas frente a lo habitual', 'As vendas face ao habitual', 'Le vendite rispetto al solito', 'Sales vs usual'], ['El plan de la IA, en tres pasos', 'O plano da IA, em três passos', "Il piano dell'IA, in tre passi", "The AI's plan, in three steps"],
  ['Las pruebas de que es real', 'As provas de que é real', 'Le prove che è reale', "The evidence that it's real"], ['De dónde sale su número', 'De onde vem o seu número', 'Da dove viene il suo numero', 'Where its number comes from'],
  ['Lo perdido y lo que cuesta esperar', 'O perdido e o que custa esperar', 'Quanto si è perso e quanto costa aspettare', "What's been lost and the cost of waiting"],
  ['Lo vendido de más y cuánto suma si dura', 'O vendido a mais e quanto soma se durar', 'Le vendite in più e quanto sommano se dura', 'Extra sales and how much they add if it lasts'],
  ['Pregunta a la IA sobre este caso', 'Pergunte à IA sobre este caso', "Chiedi all'IA su questo caso", 'Ask the AI about this case'], ['Cómo se calcula cada cifra', 'Como se calcula cada número', 'Come si calcola ogni cifra', 'How each figure is calculated'],
  ['Ventas frente a lo habitual', 'Vendas face ao habitual', 'Vendite rispetto al solito', 'Sales vs usual'], ['Semanal', 'Semanal', 'Settimanale', 'Weekly'], ['Diario', 'Diário', 'Giornaliero', 'Daily'], ['Detalle del gráfico', 'Detalhe do gráfico', 'Dettaglio del grafico', 'Chart detail'],
  ['Lo habitual', 'O habitual', 'Il solito', 'Usual'], ['Margen normal', 'Margem normal', 'Margine normale', 'Normal range'], ['En alerta', 'Em alerta', 'In allerta', 'On alert'],
  ['Ventas suavizadas frente a lo habitual', 'Vendas suavizadas face ao habitual', 'Vendite smussate rispetto al solito', 'Smoothed sales vs usual'], ['Diferencia', 'Diferença', 'Differenza', 'Difference'], ['Diferencia acumulada', 'Diferença acumulada', 'Differenza accumulata', 'Cumulative difference'],
  ['Palanca', 'Alavanca', 'Leva', 'Driver'], ['tickets', 'tickets', 'scontrini', 'tickets'], ['Nivel en el episodio', 'Nível no episódio', "Livello nell'episodio", 'Level during the episode'], ['frente a su nivel anterior', 'face ao seu nível anterior', 'rispetto al suo livello precedente', 'vs its previous level'],
  ['Otros canales del local', 'Outros canais do restaurante', 'Altri canali del locale', "The restaurant's other channels"], ['Total del local', 'Total do restaurante', 'Totale del locale', 'Restaurant total'],
  ['Aceptar el plan de la IA', 'Aceitar o plano da IA', "Accetta il piano dell'IA", 'Accept the AI plan'], ['Aceptar el plan', 'Aceitar o plano', 'Accetta il piano', 'Accept the plan'], ['Otras acciones', 'Outras ações', 'Altre azioni', 'Other actions'],
  ['Redactar correo al gerente', 'Redigir email ao gerente', 'Scrivi una mail al gestore', 'Draft an email to the manager'], ['Crear tarea suelta', 'Criar tarefa avulsa', 'Crea attività singola', 'Create a standalone task'],
  ['Posponer 7 días', 'Adiar 7 dias', 'Rimanda di 7 giorni', 'Snooze 7 days'], ['Tenía explicación', 'Tinha explicação', 'Aveva una spiegazione', 'There was an explanation'],
  ['Recibe el resumen con las cifras y el gráfico.', 'Recebe o resumo com os números e o gráfico.', 'Riceve il riepilogo con le cifre e il grafico.', 'Gets the summary with the figures and the chart.'],
  ['Tarea para esta semana, con el gerente del local.', 'Tarefa para esta semana, com o gerente do restaurante.', 'Attività per questa settimana, con il gestore del locale.', 'Task for this week, with the restaurant manager.'],
  ['Volver a mirarlo en 7 días', 'Voltar a ver dentro de 7 dias', 'Ricontrollare tra 7 giorni', 'Look at it again in 7 days'], ['Si no recupera al menos la mitad, sube a la dirección de zona.', 'Se não recuperar pelo menos metade, sobe à direção de zona.', 'Se non recupera almeno la metà, si passa alla direzione di zona.', "If it doesn't recover at least half, escalate to zone management."],
  ['Comprobar que se mantiene en su nivel.', 'Verificar que se mantém no seu nível.', 'Verificare che resti al suo livello.', 'Check it stays at its level.'], ['Si se mantiene, ver qué lo explica y si se puede llevar a locales parecidos.', 'Se se mantiver, ver o que o explica e se pode ser levado a restaurantes semelhantes.', 'Se si mantiene, capire cosa lo spiega e se si può portare in locali simili.', 'If it holds, see what explains it and whether it can be taken to similar restaurants.'],
  ['Indicación para la IA', 'Indicação para a IA', "Indicazione per l'IA", 'Instruction for the AI'], ['Pide un cambio: «el gerente está de vacaciones»…', 'Peça uma alteração: «o gerente está de férias»…', 'Chiedi una modifica: «il gestore è in ferie»…', 'Ask for a change: “the manager is on holiday”…'],
  ['Rehacer el plan', 'Refazer o plano', 'Rifai il piano', 'Redo the plan'], ['Plan rehecho por la IA con tu indicación.', 'Plano refeito pela IA com a sua indicação.', "Piano rifatto dall'IA con la tua indicazione.", 'Plan redone by the AI with your instruction.'], ['Indicación añadida al plan.', 'Indicação adicionada ao plano.', 'Indicazione aggiunta al piano.', 'Instruction added to the plan.'],
  ['Restaurantes comparables', 'Restaurantes comparáveis', 'Ristoranti comparabili', 'Comparable restaurants'], ['Festivos en el periodo', 'Feriados no período', 'Festivi nel periodo', 'Holidays in the period'], ['Campañas activas', 'Campanhas ativas', 'Campagne attive', 'Active campaigns'], ['Estacionalidad', 'Sazonalidade', 'Stagionalità', 'Seasonality'],
  ['incluida en lo habitual', 'incluída no habitual', 'inclusa nel solito', 'included in usual'], ['Por qué tiene esta prioridad', 'Porque tem esta prioridade', 'Perché ha questa priorità', 'Why it has this priority'], ['Ajustar los pesos', 'Ajustar os pesos', 'Regola i pesi', 'Adjust the weights'],
  ['Euros en juego', 'Euros em jogo', 'Euro in gioco', 'Euros at stake'], ['Severidad', 'Severidade', 'Gravità', 'Severity'], ['Duración', 'Duração', 'Durata', 'Duration'],
  ['Lo que se ha dejado de vender', 'O que se deixou de vender', 'Quanto non si è venduto', 'Sales lost'], ['Lo que se ha vendido de más', 'O que se vendeu a mais', 'Quanto si è venduto in più', 'Extra sales'],
  ['¿Cuánto cuesta esperar?', 'Quanto custa esperar?', 'Quanto costa aspettare?', 'What does waiting cost?'], ['¿Cuánto suma si se mantiene?', 'Quanto soma se se mantiver?', 'Quanto somma se si mantiene?', 'How much does it add if it holds?'],
  ['Si se corrige dentro de', 'Se for corrigido dentro de', 'Se si corregge entro', 'If it is fixed within'], ['Si sigue así durante', 'Se continuar assim durante', 'Se continua così per', 'If it keeps up for'], ['Semanas', 'Semanas', 'Settimane', 'Weeks'],
  ['Hasta hoy:', 'Até hoje:', 'Finora:', 'So far:'], ['Hasta el cierre:', 'Até ao fecho:', 'Fino alla chiusura:', 'Until closing:'], ['en 4 semanas:', 'em 4 semanas:', 'in 4 settimane:', 'in 4 weeks:'], ['Cómo terminó', 'Como terminou', 'Come è finita', 'How it ended'],
  ['Pregunta sobre esta alerta', 'Pergunta sobre este alerta', 'Domanda su questo avviso', 'Ask about this alert'], ['¿Por qué puede ser?', 'Porque pode ser?', 'Perché può essere?', 'Why might it be?'], ['¿Ha pasado antes aquí?', 'Já aconteceu aqui antes?', 'È già successo qui?', 'Has it happened here before?'],
  ['Redacta un correo al gerente', 'Redige um email ao gerente', 'Scrivi una mail al gestore', 'Draft an email to the manager'], ['Tu pregunta', 'A sua pergunta', 'La tua domanda', 'Your question'], ['O escribe tu pregunta sobre esta alerta…', 'Ou escreva a sua pergunta sobre este alerta…', 'Oppure scrivi la tua domanda su questo avviso…', 'Or type your question about this alert…'],
  ['Preguntar', 'Perguntar', 'Chiedi', 'Ask'], ['De dónde sale cada cifra', 'De onde vem cada número', 'Da dove viene ogni cifra', 'Where each figure comes from'], ['Diferencia.', 'Diferença.', 'Differenza.', 'Difference.'], ['Palanca.', 'Alavanca.', 'Leva.', 'Driver.'], ['Proyección.', 'Projeção.', 'Proiezione.', 'Projection.'], ['Detección.', 'Deteção.', 'Rilevamento.', 'Detection.'],
  ['Ventas = tickets × ticket medio en el mismo periodo.', 'Vendas = tickets × ticket médio no mesmo período.', 'Vendite = scontrini × scontrino medio nello stesso periodo.', 'Sales = tickets × average ticket over the same period.'],
  ['Desviación actual aplicada a lo habitual de las próximas 4 semanas.', 'Desvio atual aplicado ao habitual das próximas 4 semanas.', 'Scostamento attuale applicato al solito delle prossime 4 settimane.', 'Current deviation applied to the usual level of the next 4 weeks.'],
  ['Nivel reciente frente al previo, por día de la semana, confirmado por un segundo modelo.', 'Nível recente face ao anterior, por dia da semana, confirmado por um segundo modelo.', 'Livello recente rispetto al precedente, per giorno della settimana, confermato da un secondo modello.', 'Recent level vs previous one, by weekday, confirmed by a second model.'],
  ['¿Te ha servido?', 'Foi útil?', 'Ti è stato utile?', 'Was this useful?'], ['Sí, era real', 'Sim, era real', 'Sì, era reale', 'Yes, it was real'], ['Falsa alarma', 'Falso alarme', 'Falso allarme', 'False alarm'], ['Explicación · cifras comprobadas', 'Explicação · números verificados', 'Spiegazione · cifre verificate', 'Explanation · figures checked'],
  ['Para responder preguntas libres hace falta la IA conectada (vigia servir con una clave configurada). Mientras, esto es lo que Vigía sabe de esta alerta:', 'Para responder a perguntas livres é preciso ter a IA ligada (vigia servir com uma chave configurada). Entretanto, isto é o que o Vigía sabe deste alerta:', "Per rispondere a domande libere serve l'IA collegata (vigia servir con una chiave configurata). Intanto, ecco cosa sa Vigía di questo avviso:", 'Free-form questions need the AI connected (vigia servir with a key configured). Meanwhile, this is what Vigía knows about this alert:'],
  // tareas
  ['Pendiente', 'Pendente', 'In sospeso', 'Pending'], ['En curso', 'Em curso', 'In corso', 'In progress'], ['Hecho', 'Feito', 'Fatto', 'Done'], ['Hecha', 'Feita', 'Fatta', 'Done'], ['Hechas', 'Feitas', 'Fatte', 'Done'], ['Pendientes', 'Pendentes', 'In sospeso', 'Pending'],
  ['Lo que sale de los planes aceptados. Pulsa para avanzar cada tarea.', 'O que sai dos planos aceites. Toque para avançar cada tarefa.', 'Ciò che esce dai piani accettati. Tocca per far avanzare ogni attività.', 'What comes out of accepted plans. Tap to move each task forward.'],
  ['Acepta el plan de una alerta y sus pasos llegarán aquí.', 'Aceite o plano de um alerta e os seus passos chegarão aqui.', 'Accetta il piano di un avviso e i suoi passi arriveranno qui.', "Accept an alert's plan and its steps will land here."], ['Nada por aquí.', 'Nada por aqui.', 'Niente qui.', 'Nothing here.'],
  // ajustes y guía
  ['Preferencias', 'Preferências', 'Preferenze', 'Preferences'], ['Preferencias de la demo y una guía rápida para leer Vigía.', 'Preferências da demo e um guia rápido para ler o Vigía.', 'Preferenze della demo e una guida rapida per leggere Vigía.', 'Demo preferences and a quick guide to reading Vigía.'],
  ['Para salas con poca luz', 'Para salas com pouca luz', 'Per sale poco illuminate', 'For dimly lit rooms'], ['Sonido al completar', 'Som ao concluir', 'Suono al completamento', 'Sound on completion'], ['Sonido', 'Som', 'Suono', 'Sound'], ['Un tono suave al asignar o terminar', 'Um tom suave ao atribuir ou terminar', 'Un tono delicato quando assegni o finisci', 'A soft tone when assigning or finishing'],
  ['Idioma', 'Idioma', 'Lingua', 'Language'], ['Interfaz, alertas y asistente', 'Interface, alertas e assistente', 'Interfaccia, avvisi e assistente', 'Interface, alerts and assistant'],
  ['Pesos de la prioridad', 'Pesos da prioridade', 'Pesi della priorità', 'Priority weights'], ['Guía rápida', 'Guia rápido', 'Guida rapida', 'Quick guide'], ['Pesos restablecidos', 'Pesos repostos', 'Pesi ripristinati', 'Weights reset'],
  ['Cómo leer una alerta', 'Como ler um alerta', 'Come leggere un avviso', 'How to read an alert'],
  ['Cada alerta resume qué pasa en una frase, cómo va su serie frente a lo habitual y su prioridad (de 0 a 100). Al abrirla, el índice de arriba te lleva a cada sección: resumen, ventas, qué hacer, por qué no es ruido, prioridad, impacto y fuentes. Cualquier sección se pliega pulsando su título.',
    'Cada alerta resume o que se passa numa frase, como vai a série face ao habitual e a sua prioridade (de 0 a 100). Ao abri-lo, o índice leva-o a cada secção: resumo, vendas, o que fazer, porque não é ruído, prioridade, impacto e fontes. Qualquer secção recolhe-se tocando no título.',
    "Ogni avviso riassume cosa succede in una frase, come va la serie rispetto al solito e la sua priorità (da 0 a 100). Aprendolo, l'indice ti porta a ogni sezione: riepilogo, vendite, cosa fare, perché non è rumore, priorità, impatto e fonti. Ogni sezione si richiude toccando il titolo.",
    'Each alert sums up what is happening in one sentence, how its series compares with usual and its priority (0 to 100). When you open it, the index takes you to each section: summary, sales, what to do, why it isn’t noise, priority, impact and sources. Any section folds away when you tap its title.'],
  ['Qué significa la prioridad', 'O que significa a prioridade', 'Cosa significa la priorità', 'What the priority means'],
  ['Combina los euros en juego, lo rara que es la desviación para ese local y cuántos días dura. Puedes cambiar el peso de cada una en la sección «Prioridad» de cualquier alerta y todo se reordena.',
    'Combina os euros em jogo, quão rara é a variação para esse restaurante e quantos dias dura. Pode alterar o peso de cada um na secção «Prioridade» de qualquer alerta e tudo se reordena.',
    "Combina gli euro in gioco, quanto è insolito lo scostamento per quel locale e quanti giorni dura. Puoi cambiare il peso di ciascuno nella sezione «Priorità» di qualsiasi avviso e tutto si riordina.",
    'It combines the euros at stake, how unusual the deviation is for that restaurant and how many days it lasts. You can change the weight of each in the “Priority” section of any alert and everything re-sorts.'],
  ['El plan de la IA y las tareas', 'O plano da IA e as tarefas', "Il piano dell'IA e le attività", "The AI's plan and tasks"],
  ['Cada alerta trae un plan de tres pasos. Al aceptarlo, los pasos pasan a Tareas, donde los avanzas de «Pendiente» a «Hecho».', 'Cada alerta traz um plano de três passos. Ao aceitá-lo, os passos passam para Tarefas, onde os avança de «Pendente» a «Feito».', 'Ogni avviso porta un piano in tre passi. Accettandolo, i passi passano ad Attività, dove li fai avanzare da «In sospeso» a «Fatto».', 'Each alert comes with a three-step plan. When you accept it, the steps move to Tasks, where you take them from “Pending” to “Done”.'],
  ['Buscar y filtrar', 'Pesquisar e filtrar', 'Cercare e filtrare', 'Search and filter'],
  ['Escribe como hablas: «BK de Madrid que caen», «drive abiertas», «Sevilla». También puedes abrir los filtros y combinarlos.', 'Escreva como fala: «BK de Madrid que caem», «drive abertos», «Sevilha». Também pode abrir os filtros e combiná-los.', 'Scrivi come parli: «BK di Madrid in calo», «drive aperti», «Siviglia». Puoi anche aprire i filtri e combinarli.', 'Type the way you talk: “BK in Madrid dropping”, “open drive-thru”, “Sevilla”. You can also open the filters and combine them.'],
  ['El asistente', 'O assistente', "L'assistente", 'The assistant'],
  ['El círculo de abajo a la derecha. Púlsalo (o pulsa /) y pregunta. Si escribes una frase sin interrogación, filtra las alertas por ti.', 'O círculo em baixo à direita. Toque nele (ou prima /) e pergunte. Se escrever uma frase sem ponto de interrogação, filtra os alertas por si.', "Il cerchio in basso a destra. Toccalo (o premi /) e chiedi. Se scrivi una frase senza punto di domanda, filtra gli avvisi per te.", 'The circle at the bottom right. Tap it (or press /) and ask. If you type a sentence without a question mark, it filters the alerts for you.'],
  ['La red y los 1.300 locales', 'A rede e os 1.300 restaurantes', 'La rete e i 1.300 locali', 'The network and its 1,300 restaurants'],
  ['El mapa agrupa los locales por región; al pulsar una, se acerca a sus locales. La tabla por niveles se despliega: país, región y local. «Rebobinar» reproduce cómo habría avisado Vigía día a día.', 'O mapa agrupa os restaurantes por região; ao tocar numa, aproxima-se dos seus restaurantes. A tabela por níveis expande-se: país, região e restaurante. «Rebobinar» reproduz como o Vigía teria avisado dia a dia.', "La mappa raggruppa i locali per regione; toccandone una, si avvicina ai suoi locali. La tabella per livelli si espande: paese, regione e locale. «Riavvolgi» mostra come Vigía avrebbe avvisato giorno per giorno.", 'The map groups restaurants by region; tap one to zoom into its restaurants. The level table expands: country, region and restaurant. “Rewind” replays how Vigía would have alerted day by day.'],
  ['Atajos', 'Atalhos', 'Scorciatoie', 'Shortcuts'], ['/ abre el asistente', '/ abre o assistente', "/ apre l'assistente", '/ opens the assistant'], ['Esc cierra paneles.', 'Esc fecha painéis.', 'Esc chiude i pannelli.', 'Esc closes panels.'],
  // asistente
  ['Abrir el asistente de Vigía', 'Abrir o assistente do Vigía', "Apri l'assistente di Vigía", 'Open the Vigía assistant'], ['Asistente de Vigía', 'Assistente do Vigía', 'Assistente di Vigía', 'Vigía assistant'], ['Pregunta a Vigía', 'Pergunte ao Vigía', 'Chiedi a Vigía', 'Ask Vigía'],
  ['La IA redacta; las cifras salen del motor', 'A IA redige; os números saem do motor', "L'IA scrive; le cifre escono dal motore", 'The AI writes; the figures come from the engine'], ['Pregunta o escribe para filtrar…', 'Pergunte ou escreva para filtrar…', 'Chiedi o scrivi per filtrare…', 'Ask or type to filter…'],
  ['Hola. Puedo contarte qué mirar primero, explicar una alerta, comparar regiones o preparar un correo.', 'Olá. Posso dizer-lhe o que ver primeiro, explicar um alerta, comparar regiões ou preparar um email.', 'Ciao. Posso dirti cosa guardare per primo, spiegare un avviso, confrontare regioni o preparare una mail.', 'Hi. I can tell you what to look at first, explain an alert, compare regions or draft an email.'],
  ['Si escribes algo como «BK de Madrid que caen», filtro la lista por ti.', 'Se escrever algo como «BK de Madrid que caem», filtro a lista por si.', 'Se scrivi qualcosa come «BK di Madrid in calo», filtro la lista per te.', 'If you type something like “BK in Madrid dropping”, I filter the list for you.'],
  ['Demo: respuestas generadas en el navegador', 'Demo: respostas geradas no navegador', 'Demo: risposte generate nel browser', 'Demo: answers generated in the browser'], ['Respuestas preparadas en el navegador con los datos de Vigía', 'Respostas preparadas no navegador com os dados do Vigía', 'Risposte preparate nel browser con i dati di Vigía', 'Answers prepared in the browser with Vigía data'],
  ['Cifras de Vigía, comprobadas', 'Números do Vigía, verificados', 'Cifre di Vigía, verificate', 'Vigía figures, checked'], ['Redactado por la IA · cifras comprobadas por el motor', 'Redigido pela IA · números verificados pelo motor', "Scritto dall'IA · cifre verificate dal motore", 'Written by the AI · figures checked by the engine'],
  ['¿Qué tengo que mirar primero?', 'O que tenho de ver primeiro?', 'Cosa devo guardare per primo?', 'What should I look at first?'], ['¿Qué pasa con el Delivery en España?', 'O que se passa com o Delivery em Espanha?', 'Cosa succede al Delivery in Spagna?', "What's going on with Delivery in Spain?"],
  ['¿Quién está mejorando?', 'Quem está a melhorar?', 'Chi sta migliorando?', "Who's improving?"], ['¿Quién pierde ventas poco a poco?', 'Quem perde vendas pouco a pouco?', 'Chi perde vendite a poco a poco?', "Who's slowly losing sales?"], ['Resume la semana para mi jefe', 'Resume a semana para o meu chefe', 'Riassumi la settimana per il mio capo', 'Sum up the week for my boss'], ['Simula 4 semanas más', 'Simula mais 4 semanas', 'Simula altre 4 settimane', 'Simulate 4 more weeks'],
  ['Puedo responder sobre alertas, restaurantes, regiones, canales o la red completa. Prueba con una de estas:', 'Posso responder sobre alertas, restaurantes, regiões, canais ou a rede completa. Experimente uma destas:', "Posso rispondere su avvisi, ristoranti, regioni, canali o l'intera rete. Prova una di queste:", 'I can answer about alerts, restaurants, regions, channels or the whole network. Try one of these:'],
  ['Hecho: he filtrado la lista por', 'Feito: filtrei a lista por', 'Fatto: ho filtrato la lista per', 'Done: I filtered the list by'], ['Te dejo un borrador:', 'Aqui tem um rascunho:', 'Ecco una bozza:', "Here's a draft:"], ['Prioridades:', 'Prioridades:', 'Priorità:', 'Priorities:'],
  ['Tiene una alerta abierta:', 'Tem um alerta aberto:', 'Ha un avviso aperto:', 'It has one open alert:'], ['No tiene alertas abiertas; estas son las últimas importantes:', 'Não tem alertas abertos; estes são os últimos importantes:', 'Non ha avvisi aperti; questi sono gli ultimi importanti:', 'It has no open alerts; these are the latest important ones:'],
  ['No tiene alertas prioritarias recientes.', 'Não tem alertas prioritários recentes.', 'Non ha avvisi prioritari recenti.', 'It has no recent priority alerts.'], ['Ninguno con alerta abierta.', 'Nenhum com alerta aberto.', 'Nessuno con avviso aperto.', 'None with an open alert.'],
  // avisos
  ['Copiado', 'Copiado', 'Copiato', 'Copied'], ['Copiado.', 'Copiado.', 'Copiato.', 'Copied.'], ['No se pudo copiar desde aquí', 'Não foi possível copiar daqui', 'Impossibile copiare da qui', "Couldn't copy from here"], ['No se pudo copiar desde aquí.', 'Não foi possível copiar daqui.', 'Impossibile copiare da qui.', "Couldn't copy from here."],
  ['Gracias: Vigía usará tu valoración para afinar.', 'Obrigado: o Vigía usará a sua avaliação para afinar.', 'Grazie: Vigía userà la tua valutazione per affinarsi.', 'Thanks: Vigía will use your rating to fine-tune.'], ['Marcada como explicada.', 'Marcado como explicado.', 'Segnato come spiegato.', 'Marked as explained.'],
  ['No se pudo guardar la valoración en el servidor.', 'Não foi possível guardar a avaliação no servidor.', 'Impossibile salvare la valutazione sul server.', "Couldn't save the rating on the server."], ['Plan aceptado: 3 tareas en tu bandeja', 'Plano aceite: 3 tarefas na sua caixa', 'Piano accettato: 3 attività nella tua casella', 'Plan accepted: 3 tasks in your inbox'],
  ['Tarea creada en la bandeja.', 'Tarefa criada na caixa.', 'Attività creata nella casella.', 'Task created in the inbox.'], ['Valoración guardada. Gracias: servirá para afinar Vigía.', 'Avaliação guardada. Obrigado: servirá para afinar o Vigía.', 'Valutazione salvata. Grazie: servirà ad affinare Vigía.', 'Rating saved. Thanks: it will help fine-tune Vigía.'],
  ['¡Bandeja al día!', 'Caixa em dia!', 'Casella in ordine!', 'Inbox up to date!'], ['Deshacer', 'Anular', 'Annulla', 'Undo'],
  // correo e informe
  ['Hola:', 'Olá,', 'Ciao,', 'Hi,'], ['Gracias.', 'Obrigado.', 'Grazie.', 'Thanks.'],
  // zonas
  ['Este', 'Leste', 'Est', 'East'], ['Sur', 'Sul', 'Sud', 'South'], ['Norte', 'Norte', 'Nord', 'North'], ['Oeste', 'Oeste', 'Ovest', 'West'], ['Centro', 'Centro', 'Centro', 'Central'],
  ['alta', 'alta', 'alta', 'high'], ['media', 'média', 'media', 'medium'], ['baja', 'baixa', 'bassa', 'low'],
  ['Alertas abiertas', 'Alertas abertos', 'Avvisi aperti', 'Open alerts'], ['Vendido', 'Vendido', 'Venduto', 'Sold'],
  ['Busca o filtra: «BK de Madrid que caen», «drive abiertas»…', 'Pesquise ou filtre: «BK de Madrid que caem», «drive abertos»…', 'Cerca o filtra: «BK di Madrid in calo», «drive aperti»…', 'Search or filter: “BK in Madrid dropping”, “open drive-thru”…'],
  ['Hola. Puedo contarte qué mirar primero, explicar una alerta, comparar regiones o preparar un correo. Si escribes algo como «BK de Madrid que caen», filtro la lista por ti.',
    'Olá. Posso dizer-lhe o que ver primeiro, explicar um alerta, comparar regiões ou preparar um email. Se escrever algo como «BK de Madrid que caem», filtro a lista por si.',
    'Ciao. Posso dirti cosa guardare per primo, spiegare un avviso, confrontare regioni o preparare una mail. Se scrivi qualcosa come «BK di Madrid in calo», filtro la lista per te.',
    'Hi. I can tell you what to look at first, explain an alert, compare regions or draft an email. If you type something like “BK in Madrid dropping”, I filter the list for you.'],
  // festivos de los datos de ejemplo (los reales llegarán con sus nombres)
  ['Fiesta Nacional', 'Dia Nacional de Espanha', 'Festa nazionale spagnola', 'Spanish National Day'], ['Todos los Santos', 'Dia de Todos os Santos', 'Ognissanti', "All Saints' Day"], ['Asunción', 'Assunção', 'Assunzione', 'Assumption Day'],
  ['Navidad', 'Natal', 'Natale', 'Christmas'], ['Año Nuevo', 'Ano Novo', 'Capodanno', "New Year's Day"], ['Reyes', 'Dia de Reis', 'Epifania', 'Epiphany'], ['Viernes Santo', 'Sexta-feira Santa', 'Venerdì Santo', 'Good Friday'],
];

/* Frases con datos: [patrón, pt, it, en]. $1 copia el dato tal cual; {1} lo traduce (si es un texto conocido). */
const PATRONES = [
  [/^Alerta (\d+)$/, 'Alerta $1', 'Avviso $1', 'Alert $1'],
  [/^precisión (.+)$/, 'precisão $1', 'precisione $1', 'precision $1'],
  [/^Si aceptas el plan de alguna, sus pasos irán a la bandeja de tareas\. El resto de la red está en su nivel \((.+) en cuatro semanas\)\. La baraja vuelve a empezar\.$/,
    'Se aceitar o plano de algum, os seus passos irão para a caixa de tarefas. O resto da rede está no seu nível ($1 em quatro semanas). O baralho volta ao início.',
    'Se accetti il piano di uno, i suoi passi andranno nella casella delle attività. Il resto della rete è al suo livello ($1 in quattro settimane). Il mazzo ricomincia.',
    'If you accept the plan for one, its steps go to the task inbox. The rest of the network is at its level ($1 over four weeks). The deck starts over.'],
  [/^(.+), ajustado$/, '{lista:1}, ajustado', '{lista:1}, corretto', '{lista:1}, adjusted'], [/^(.+), descontada$/, '{lista:1}, descontada', '{lista:1}, scontata', '{lista:1}, taken out'],
  [/^Campaña (.+)$/, 'Campanha $1', 'Campagna $1', 'Campaign $1'],
  [/^Prioridad (\d+) de 100$/, 'Prioridade $1 de 100', 'Priorità $1 su 100', 'Priority $1 of 100'],
  [/^(\d+) de 100$/, '$1 de 100', '$1 su 100', '$1 of 100'],
  [/^(\d+) de (\d+)$/, '$1 de $2', '$1 di $2', '$1 of $2'],
  [/^prioridad (alta|media|baja)$/, 'prioridade {1}', 'priorità {1}', '{1} priority'],
  [/^(\d+) de prioridad alta$/, '$1 de prioridade alta', '$1 ad alta priorità', '$1 high priority'],
  [/^(Euros en juego|Severidad|Duración) · peso (\d+)$/, '{1} · peso $2', '{1} · peso $2', '{1} · weight $2'],
  [/^€ (\d+) · severidad (\d+) · duración (\d+)$/, '€ $1 · severidade $2 · duração $3', '€ $1 · gravità $2 · durata $3', '€ $1 · severity $2 · duration $3'],
  [/^1 día$/, '1 dia', '1 giorno', '1 day'], [/^(\d+) días$/, '$1 dias', '$1 giorni', '$1 days'], [/^(\d+) d$/, '$1 d', '$1 g', '$1 d'],
  [/^1 semana$/, '1 semana', '1 settimana', '1 week'], [/^(\d+) semanas$/, '$1 semanas', '$1 settimane', '$1 weeks'],
  [/^(\d+) locales$/, '$1 restaurantes', '$1 locali', '$1 restaurants'], [/^(\d+) loc\.$/, '$1 rest.', '$1 loc.', '$1 rest.'], [/^(\d+) restaurantes$/, '$1 restaurantes', '$1 ristoranti', '$1 restaurants'],
  [/^(\d+) regiones$/, '$1 regiões', '$1 regioni', '$1 regions'], [/^1 abierta$/, '1 aberto', '1 aperto', '1 open'], [/^(\d+) abiertas$/, '$1 abertos', '$1 aperti', '$1 open'],
  [/^(Abiertas|Cerradas|Pendientes|En curso|Hechas) · (\d+)$/, '{1} · $2', '{1} · $2', '{1} · $2'],
  [/^1 alerta$/, '1 alerta', '1 avviso', '1 alert'], [/^(\d+) alertas$/, '$1 alertas', '$1 avvisi', '$1 alerts'],
  [/^la red (.+) esa semana$/, 'a rede $1 nessa semana', 'la rete $1 quella settimana', 'network $1 that week'],
  [/^(\d+) alertas\. Pulsa una para abrirla; la prioridad es el número del anillo\.$/, '$1 alertas. Toque num para o abrir; a prioridade é o número do anel.', "$1 avvisi. Toccane uno per aprirlo; la priorità è il numero nell'anello.", '$1 alerts. Tap one to open it; the priority is the number in the ring.'],
  [/^(\d+) alertas con tus filtros\. Pulsa una para abrirla; la prioridad es el número del anillo\.$/, '$1 alertas com os seus filtros. Toque num para o abrir; a prioridade é o número do anel.', "$1 avvisi con i tuoi filtri. Toccane uno per aprirlo; la priorità è il numero nell'anello.", '$1 alerts with your filters. Tap one to open it; the priority is the number in the ring.'],
  [/^(.+): (\d+) locales, (.+)$/, '$1: $2 restaurantes, $3', '$1: $2 locali, $3', '$1: $2 restaurants, $3'],
  [/^(.+) sobre lo habitual$/, '$1 face ao habitual', '$1 rispetto al solito', '$1 vs usual'], [/^(.+) frente a lo habitual$/, '$1 face ao habitual', '$1 rispetto al solito', '$1 vs usual'],
  [/^(.+) frente a su nivel$/, '$1 face ao seu nível', '$1 rispetto al suo livello', '$1 vs its level'],
  [/^(.+) hasta hoy y (.+) más si sigue así$/, '$1 até hoje e $2 mais se continuar assim', '$1 finora e $2 in più se continua così', '$1 so far and $2 more if it keeps up'],
  [/^(.+) hasta hoy y (.+) más si sigue igual$/, '$1 até hoje e $2 mais se nada mudar', '$1 finora e $2 in più se nulla cambia', '$1 so far and $2 more if nothing changes'],
  [/^(.+) días después$/, '$1 dias depois', '$1 giorni dopo', '$1 days later'], [/^(.+) empieza$/, '$1 começa', 'inizia il $1', '$1 starts'], [/^empieza$/, 'começa', 'inizia', 'starts'], [/^Vigía avisa$/, 'o Vigía avisa', 'Vigía avvisa', 'Vigía alerts'],
  [/^Hoy hay 1 cosa que mirar\.$/, 'Hoje há 1 coisa para ver.', "Oggi c'è 1 cosa da guardare.", 'There is 1 thing to look at today.'], [/^Hoy hay (\d+) cosas que mirar\.$/, 'Hoje há $1 coisas para ver.', 'Oggi ci sono $1 cose da guardare.', 'There are $1 things to look at today.'],
  [/^(\d+) alertas abiertas, de más a menos prioritaria\. Pasa la carta y va al final del mazo\.$/, '$1 alertas abertos, do mais ao menos prioritário. Passe a carta e ela vai para o fim do baralho.', '$1 avvisi aperti, dal più al meno prioritario. Passa la carta e va in fondo al mazzo.', '$1 open alerts, from highest to lowest priority. Swipe a card and it goes to the back of the deck.'],
  [/^Duró (\d+) días y se cerró el (.+)\. Vigía avisó (\d+) días después de empezar\.$/, 'Durou $1 dias e terminou a $2. O Vigía avisou $3 dias depois de começar.', 'È durato $1 giorni e si è chiuso il $2. Vigía ha avvisato $3 giorni dopo l\'inizio.', 'It lasted $1 days and closed on $2. Vigía flagged it $3 days after it started.'],
  [/^Datos hasta el (.+)$/, 'Dados até $1', 'Dati fino al $1', 'Data up to $1'],
  [/^de (.+) si siguen 4 semanas$/, 'de $1 se continuarem 4 semanas', 'di $1 se continuano 4 settimane', 'of $1 if it goes on 4 weeks'],
  [/^si siguen 1 semana$/, 'se continuarem 1 semana', 'se continuano 1 settimana', 'if it goes on 1 week'], [/^si siguen (\d+) semanas$/, 'se continuarem $1 semanas', 'se continuano $1 settimane', 'if it goes on $1 weeks'], [/^Si sigue igual, (\d+) semanas?$/, 'Se continuar igual, $1 semanas', 'Se resta così, $1 settimane', 'If nothing changes, $1 weeks'],
  [/^Gira el dial: semanas sin actuar sobre las (\d+) caídas abiertas\.$/, 'Rode o seletor: semanas sem agir sobre as $1 quedas abertas.', 'Gira la manopola: settimane senza intervenire sui $1 cali aperti.', 'Turn the dial: weeks without acting on the $1 open drops.'],
  [/^habitual (.+)$/, 'habitual $1', 'solito $1', 'usual $1'], [/^ticket medio (.+)$/, 'ticket médio $1', 'scontrino medio $1', 'avg. ticket $1'], [/^(.+), ya descontado$/, '$1, já descontado', '$1, già scontato', '$1, already taken out'],
  [/^también: (.+)$/, 'também: {canales:1}', 'anche: {canales:1}', 'also: {canales:1}'],
  [/^Suma de real − esperado del (.+) al (.+): (.+) frente a (.+)\.$/, 'Soma de real − esperado de $1 a $2: $3 face a $4.', 'Somma di reale − atteso dal $1 al $2: $3 rispetto a $4.', 'Sum of actual − expected from $1 to $2: $3 vs $4.'],
  [/^Semana del (.+)$/, 'Semana de $1', 'Settimana del $1', 'Week of $1'], [/^Semana en torno al (.+)$/, 'Semana à volta de $1', 'Settimana intorno al $1', 'Week around $1'],
  [/^Real (.+)$/, 'Real $1', 'Reale $1', 'Actual $1'], [/^Lo habitual (.+)$/, 'O habitual $1', 'Il solito $1', 'Usual $1'], [/^(.+) vendidos$/, '$1 vendidos', '$1 venduti', '$1 sold'],
  [/^(\d+) con alerta abierta\.?$/, '$1 com alerta aberto', '$1 con avviso aperto', '$1 with an open alert'],
  [/^(.+), (España|Portugal|Italia)$/, '$1, {2}', '$1, {2}', '$1, {2}'], [/^zona (.+)$/, 'zona {1}', 'zona {1}', '{1} zone'],
  [/^Asignar a la responsable de la zona (.+)$/, 'Atribuir à responsável da zona {1}', 'Assegnare alla responsabile della zona {1}', 'Assign to the {1} zone manager'],
  [/^Asignar a la zona (.+)$/, 'Atribuir à zona {1}', 'Assegna alla zona {1}', 'Assign to the {1} zone'],
  [/^Asignada a la responsable de la zona (.+)\.$/, 'Atribuído à responsável da zona {1}.', 'Assegnato alla responsabile della zona {1}.', 'Assigned to the {1} zone manager.'], [/^Asignada a la zona (.+)$/, 'Atribuído à zona {1}', 'Assegnato alla zona {1}', 'Assigned to the {1} zone'],
  [/^Plan aceptado: 3 tareas en la bandeja de (.+)\.$/, 'Plano aceite: 3 tarefas na caixa de {1}.', 'Piano accettato: 3 attività nella casella di {1}.', 'Plan accepted: 3 tasks in the {1} inbox.'],
  [/^Pospuesta 7 días: volverá a aparecer el (.+?)\.?$/, 'Adiado 7 dias: voltará a aparecer a $1.', 'Rimandato di 7 giorni: ricomparirà il $1.', 'Snoozed 7 days: it will come back on $1.'],
  [/^Tienes (\d+) tareas pendientes en la bandeja\.$/, 'Tem $1 tarefas pendentes na caixa.', 'Hai $1 attività in sospeso nella casella.', 'You have $1 pending tasks in your inbox.'], [/^(\d+) por hacer\.$/, '$1 por fazer.', '$1 da fare.', '$1 to do.'],
  [/^(\d+) de (\d+) tareas hechas, (\d+) en curso, (\d+) pendientes$/, '$1 de $2 tarefas feitas, $3 em curso, $4 pendentes', '$1 di $2 attività fatte, $3 in corso, $4 in sospeso', '$1 of $2 tasks done, $3 in progress, $4 pending'],
  [/^Teniendo en cuenta: «(.+)»\.$/, 'Tendo em conta: «$1».', 'Tenendo conto di: «$1».', 'Taking into account: “$1”.'],
  // asistente local
  [/^Empieza por estas (\d+), ordenadas por prioridad\. La primera, (.+) \((.+)\), lleva (\d+) días y acumula (.+)\.$/, 'Comece por estes $1, ordenados por prioridade. O primeiro, $2 ({3}), dura há $4 dias e acumula $5.', 'Inizia da questi $1, ordinati per priorità. Il primo, $2 ({3}), dura da $4 giorni e accumula $5.', 'Start with these $1, sorted by priority. The first, $2 ({3}), has lasted $4 days and adds up to $5.'],
  [/^Ahora mismo no hay alertas abiertas: la red está en su nivel \((.+) en cuatro semanas\)\. Las últimas cerradas siguen en Alertas\.$/, 'Neste momento não há alertas abertos: a rede está no seu nível ($1 em quatro semanas). Os últimos fechados continuam em Alertas.', 'Al momento non ci sono avvisi aperti: la rete è al suo livello ($1 in quattro settimane). Gli ultimi chiusi restano in Avvisi.', 'There are no open alerts right now: the network is at its level ($1 over four weeks). The latest closed ones are still under Alerts.'],
  [/^Los que más mejoran en 4 semanas: (.+)\.$/, 'Os que mais melhoram em 4 semanas: $1.', 'Quelli che migliorano di più in 4 settimane: $1.', 'Biggest improvers over 4 weeks: $1.'],
  [/^(\d+) restaurantes pierden ventas poco a poco \(cambio de tendencia\) entre las alertas prioritarias\. Son las más difíciles de ver a ojo:$/, '$1 restaurantes perdem vendas pouco a pouco (mudança de tendência) entre os alertas prioritários. São os mais difíceis de ver a olho:', '$1 ristoranti perdono vendite a poco a poco (cambio di tendenza) tra gli avvisi prioritari. Sono i più difficili da vedere a occhio:', '$1 restaurants are slowly losing sales (trend change) among the priority alerts. They are the hardest to spot by eye:'],
  [/^Si las (\d+) caídas abiertas siguen igual, en 4 semanas se dejarían de vender (.+) más, sobre los (.+) ya perdidos\.$/, 'Se as $1 quedas abertas continuarem iguais, em 4 semanas deixar-se-iam de vender mais $2, além dos $3 já perdidos.', 'Se i $1 cali aperti restano così, in 4 settimane si venderebbero $2 in meno, oltre ai $3 già persi.', 'If the $1 open drops stay the same, another $2 in sales would be lost over 4 weeks, on top of the $3 already lost.'],
  [/^(.+) ha tenido (\d+) alertas en los últimos 12 meses\.$/, '$1 teve $2 alertas nos últimos 12 meses.', '$1 ha avuto $2 avvisi negli ultimi 12 mesi.', '$1 has had $2 alerts in the last 12 months.'],
  [/^(.+) \((.+), (.+)\) va (.+) frente a su nivel en las últimas 4 semanas\. (.+)$/, '$1 ($2, $3) vai $4 face ao seu nível nas últimas 4 semanas. {5}', '$1 ($2, $3) è a $4 rispetto al suo livello nelle ultime 4 settimane. {5}', '$1 ($2, $3) is $4 vs its level over the last 4 weeks. {5}'],
  [/^Tiene (\d+) alertas abiertas:$/, 'Tem $1 alertas abertos:', 'Ha $1 avvisi aperti:', 'It has $1 open alerts:'],
  [/^(.+): (\d+) locales, (.+) frente a su nivel en 4 semanas\. (.+)$/, '$1: $2 restaurantes, $3 face ao seu nível em 4 semanas. {4}', '$1: $2 locali, $3 rispetto al suo livello in 4 settimane. {4}', '$1: $2 restaurants, $3 vs its level over 4 weeks. {4}'],
  [/^(.+): hay una alerta abierta\.$/, '{1}: há um alerta aberto.', '{1}: c\'è un avviso aperto.', '{1}: there is one open alert.'], [/^(.+): hay (\d+) alertas abiertas\.$/, '{1}: há $2 alertas abertos.', '{1}: ci sono $2 avvisi aperti.', '{1}: there are $2 open alerts.'],
  [/^(.+): ahora mismo no hay ninguna alerta abierta\. El canal está en su nivel\.$/, '{1}: neste momento não há nenhum alerta aberto. O canal está no seu nível.', '{1}: al momento non c\'è nessun avviso aperto. Il canale è al suo livello.', '{1}: there are no open alerts right now. The channel is at its level.'],
  [/^(.+) en (España|Portugal|Italia)$/, '{1} em {2}', '{1} in {2}', '{1} in {2}'],
  [/^Lo que encaja con los datos: la variación viene sobre todo de el número de tickets \((.+)\), no del gasto por cliente \((.+)\)\. Los locales comparables se movieron (.+) y eso ya está descontado\. Por dónde empezar: (.+)$/s,
    'O que bate com os dados: a variação vem sobretudo do número de tickets ($1), não do gasto por cliente ($2). Os restaurantes comparáveis moveram-se $3 e isso já está descontado. Por onde começar: $4',
    'Ciò che torna con i dati: la variazione viene soprattutto dal numero di scontrini ($1), non dalla spesa per cliente ($2). I locali comparabili si sono mossi del $3 e questo è già scontato. Da dove iniziare: $4',
    'What fits the data: the change comes mainly from the number of tickets ($1), not from spend per customer ($2). Comparable restaurants moved $3 and that is already taken out. Where to start: $4'],
  [/^Lo que encaja con los datos: la variación viene sobre todo de el ticket medio \((.+)\), no del número de clientes \((.+)\)\. Los locales comparables se movieron (.+) y eso ya está descontado\. Por dónde empezar: (.+)$/s,
    'O que bate com os dados: a variação vem sobretudo do ticket médio ($1), não do número de clientes ($2). Os restaurantes comparáveis moveram-se $3 e isso já está descontado. Por onde começar: $4',
    'Ciò che torna con i dati: la variazione viene soprattutto dallo scontrino medio ($1), non dal numero di clienti ($2). I locali comparabili si sono mossi del $3 e questo è già scontato. Da dove iniziare: $4',
    'What fits the data: the change comes mainly from the average ticket ($1), not from the number of customers ($2). Comparable restaurants moved $3 and that is already taken out. Where to start: $4'],
  // informe y correo
  [/^Resumen de la semana del (.+) al (.+)$/, 'Resumo da semana de $1 a $2', 'Riepilogo della settimana dal $1 al $2', 'Summary of the week from $1 to $2'],
  [/^La red vendió (.+) esta semana, (.+) frente a lo habitual \((.+) en cuatro semanas\)\.$/, 'A rede vendeu $1 esta semana, $2 face ao habitual ($3 em quatro semanas).', 'La rete ha venduto $1 questa settimana, $2 rispetto al solito ($3 in quattro settimane).', 'The network sold $1 this week, $2 vs usual ($3 over four weeks).'],
  [/^Hay (\d+) alertas abiertas; las caídas acumulan (.+)\.$/, 'Há $1 alertas abertos; as quedas acumulam $2.', 'Ci sono $1 avvisi aperti; i cali accumulano $2.', 'There are $1 open alerts; drops add up to $2.'],
  [/^Qué revisar: (.+)$/s, 'O que rever: $1', 'Cosa controllare: $1', 'What to check: $1'], [/^Asunto: (.+)$/, 'Assunto: $1', 'Oggetto: $1', 'Subject: $1'],
  [/^¿Puedes revisar esta semana lo siguiente\? (.+)$/, 'Podes rever esta semana o seguinte? $1', 'Puoi controllare questa settimana quanto segue? $1', 'Could you check the following this week? $1'],
];

const _MAPA = { pt: new Map(), it: new Map(), en: new Map() };
DICC.forEach(([es, pt, it, en]) => { _MAPA.pt.set(es, pt); _MAPA.it.set(es, it); _MAPA.en.set(es, en); });
const _COL = { pt: 1, it: 2, en: 3 };

function _canales(txt) { const r = txt.replace(/Todos los canales|Para llevar|Sala|Drive/g, c => _MAPA[IDI].get(c) || c); return IDI === 'en' ? r.replace(/[ \u00a0]%/g, '%') : r; }

/* Traduce un texto en español al idioma activo. Varias líneas se traducen una a una; «a · b» por partes. */
function tr(s) {
  if (IDI === 'es' || s == null) return s;
  s = String(s);
  if (s.includes('\n')) return s.split('\n').map(tr).join('\n');
  const m = s.match(/^(\s*)([\s\S]*?)(\s*)$/), [, a, t, z] = m;
  if (!t) return s;
  return a + _tr(t) + z;
}
function _tr(t) {
  const d = _MAPA[IDI], ex = d.get(t);
  if (ex != null) return ex;
  for (const p of PATRONES) {
    const r = t.match(p[0]); if (!r) continue;
    return p[_COL[IDI]].replace(/\{canales:(\d)\}/g, (_, i) => _canales(r[+i])).replace(/\{lista:(\d)\}/g, (_, i) => r[+i].split(', ').map(_tr).join(', ')).replace(/\{(\d)\}/g, (_, i) => _tr(r[+i] || '')).replace(/\$(\d)/g, (_, i) => r[+i] ?? '');
  }
  if (t.includes(' · ')) { const ps = t.split(' · '), tt = ps.map(_tr); if (tt.some((x, i) => x !== ps[i])) return tt.join(' · '); }
  return t;
}

/* Observa el documento y traduce texto y atributos al pintarse. Guarda el original para poder cambiar de idioma. */
const _ORIG = new WeakMap(), _ORIG_AT = new WeakMap(), ATRIBUTOS = ['placeholder', 'aria-label', 'title'];
let _obs = null, _ocupado = false;
const _saltar = n => { const p = n.nodeType === 1 ? n : n.parentElement; return !p || p.closest('script,style,textarea,[data-sin-traducir]'); };
function _texto(n) {
  if (_saltar(n)) return;
  const prev = _ORIG.get(n), val = n.nodeValue;
  if (prev != null && tr(prev) === val) return;          // ya está traducido por nosotros
  _ORIG.set(n, val);
  const t = tr(val); if (t !== val) n.nodeValue = t;
}
function _atributos(el) {
  if (_saltar(el)) return;
  let o = _ORIG_AT.get(el); if (!o) { o = {}; _ORIG_AT.set(el, o); }
  for (const a of ATRIBUTOS) {
    const v = el.getAttribute(a); if (v == null) continue;
    if (o[a] != null && tr(o[a]) === v) continue;
    o[a] = v; const t = tr(v); if (t !== v) el.setAttribute(a, t);
  }
}
function _recorrer(raiz) {
  if (raiz.nodeType === 3) return _texto(raiz);
  if (raiz.nodeType !== 1) return;
  if (raiz.hasAttribute && ATRIBUTOS.some(a => raiz.hasAttribute(a))) _atributos(raiz);
  const w = document.createTreeWalker(raiz, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT);
  let n; while ((n = w.nextNode())) { if (n.nodeType === 3) _texto(n); else if (ATRIBUTOS.some(a => n.hasAttribute(a))) _atributos(n); }
}
function i18nObservar() {
  if (_obs) return;
  _obs = new MutationObserver(ms => {
    if (_ocupado) return; _ocupado = true;
    try {
      for (const m of ms) {
        if (m.type === 'characterData') _texto(m.target);
        else if (m.type === 'attributes') _atributos(m.target);
        else m.addedNodes.forEach(_recorrer);
      }
    } finally { _ocupado = false; }
  });
  _obs.observe(document.documentElement, { subtree: true, childList: true, characterData: true, attributes: true, attributeFilter: ATRIBUTOS });
  i18nRetraducir();
}
/* Vuelve a traducir todo lo que ya está pintado, partiendo siempre del original en español */
function i18nRetraducir() {
  _ocupado = true;
  try {
    const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT | NodeFilter.SHOW_ELEMENT); let n;
    while ((n = w.nextNode())) {
      if (n.nodeType === 3) { if (_saltar(n)) continue; const o = _ORIG.get(n) ?? n.nodeValue; _ORIG.set(n, o); const t = tr(o); if (n.nodeValue !== t) n.nodeValue = t; }
      else { const o = _ORIG_AT.get(n); if (o) { for (const a of ATRIBUTOS) if (o[a] != null) n.setAttribute(a, tr(o[a])); } else if (ATRIBUTOS.some(a => n.hasAttribute(a))) _atributos(n); }
    }
  } finally { _ocupado = false; }
}
