# Roborock FPV Controller

[English](README.md) · **Italiano**

Guida il tuo Roborock come un veicolo radiocomandato usando un controller e un PC Windows. Guarda la telecamera in diretta, segui il robot sulla mappa e visualizza gli avvisi di collisione direzionali direttamente sullo schermo.

![Guida FPV con minimappa HUD — mockup illustrativo](docs/mockups/01-fpv-hud.png)

Non servono Home Assistant, emulatori Android, root o firmware modificati.

## Funzionalità

- Acceleratore, retromarcia e sterzata proporzionali tramite controller.
- Video FPV in diretta, minimappa HUD ridimensionabile o mappa affiancata.
- Avvisi di collisione direzionali e vibrazione del controller, se supportata.
- Ritorno alla base e pulizia localizzata autonoma dal controller.
- Modalità sola telecamera e sola mappa, anche durante la pulizia autonoma.
- Configurazione sola aspirazione e sgancio automatico supervisionato dei mop sui robot compatibili.
- Salvataggio cifrato di login e PIN, gestione automatica del server video e watchdog per la chiusura delle sessioni.
- Un unico lanciatore con menu italiano o inglese e installazione automatica.

## Compatibilità

- **Windows 10/11 x64.** Linux e macOS non sono ancora supportati: salvataggio sicuro e supervisione dei processi utilizzano API specifiche di Windows.
- **Roborock Qrevo Edge 2:** modello utilizzato per lo sviluppo e le prove reali. Altri modelli potrebbero funzionare, ma non sono stati verificati. Per la modalità FPV serve una telecamera compatibile.
- **Controller:** testato con il controller PS4 (DualShock 4). I controller Xbox, PS5 (DualSense) e altri gamepad compatibili con SDL dovrebbero funzionare se pulsanti, analogici e grilletti sono mappati correttamente. Non sono ancora stati testati sul campo. Touchpad e vibrazione dipendono dal dispositivo e dal driver.

## Come iniziare

1. Apri [Releases](../../releases/latest), scarica **Source code (zip)** ed estrai tutto l'archivio in una cartella scrivibile.
2. Fai doppio clic su `Start.bat` e scegli **4 — Informazioni e stato robot**. Le dipendenze mancanti vengono installate automaticamente. È necessaria una connessione Internet. Se richiesto, conferma l'installazione di Python.
3. Accedi con l'email utilizzata nell'app ufficiale Roborock e inserisci il codice ricevuto via email. Se richiesto, seleziona il robot.
4. Nell'app ufficiale abilita la visione remota della telecamera e, se necessario, imposta il PIN o la sequenza grafica. Chiudi la visualizzazione live dell'app. Seleziona **2 — Solo telecamera** e inserisci il PIN già configurato per verificare il video.
5. Collega il controller tramite USB o Bluetooth. Per il primo test è consigliato USB.
6. Fai uscire il robot dalla base con i controlli ufficiali, interrompi eventuali pulizie e chiudi il controllo remoto dell'app. Scegli **1 — Guida FPV + mappa live**. Tieni il robot a vista su un pavimento libero e piano, digita `DRIVE` quando richiesto e premi una volta il dorsale destro per armare la guida.

Login e PIN vengono salvati localmente tramite la cifratura di Windows. Non devi reinserirli a ogni avvio né lanciare go2rtc manualmente.

### PIN grafico della telecamera

Se la telecamera usa una sequenza grafica, inserisci i numeri corrispondenti nell'ordine in cui tracci il pattern, senza spazi:

```text
  1   2   3
  4   5   6
  7   8   9
```

Non condividere il PIN o il pattern. Se cambia, utilizza la voce 14 del menu.

## Lanciatore

Tutte le modalità sono disponibili da `Start.bat`. Quando chiudi una modalità, premi INVIO per tornare al menu.

| Voce | Modalità |
|---|---|
| **1** | Guida FPV + mappa live (consigliata) |
| **2** | Solo telecamera |
| **3** | Solo mappa live |
| **4** | Informazioni e stato robot |
| 5 | FPV sola aspirazione |
| 6 | Configura sola aspirazione, senza movimento |
| 7 | Sgancia mop dalla base |
| 8 | FPV con regolazione aspirazione sperimentale |
| 9 | FPV con log diagnostici |
| 10 | Test collisioni a robot fermo |
| 11 | Test aspirazione sperimentale |
| 12 | Seleziona un altro robot |
| 13 | Nuova autenticazione |
| 14 | Reimposta PIN telecamera |
| 15 | Cancella sessione e PIN locali |
| 16 | Installa / ripara dipendenze |
| 17 | Cambia lingua del menu |
| 18 | Dispositivi audio e volumi |
| 19 | Volume generale voce robot |
| 20 | FPV senza audio (compatibilità) |
| 21 | Solo telecamera senza audio (compatibilità) |
| 0 | Esci |

## Comandi del controller

| Azione | PlayStation | Xbox |
|---|---|---|
| Arma / disarma | R1 | RB |
| Acceleratore | R2 | RT |
| Retromarcia | L2 | LT |
| Sterza / ruota sul posto | Analogico sinistro ↔ | Analogico sinistro ↔ |
| Stop | Cerchio | B |
| Stop / base (3 s) / base + svuotamento (6 s) | Triangolo | Y |
| Pulizia localizzata (3 s) | X | A |
| Mostra / nascondi mappa | Touchpad / SHARE o Create | View / Back |
| Mappa HUD / affiancata | OPTIONS | Menu / Start |
| Dimensione mappa | Croce ← / → | Croce ← / → |
| Parla (tieni premuto) | L1 | LB |
| Ascolto on/off | Croce ↑ | D-pad ↑ |
| Aumenta aspirazione* | L3 | Pressione analogico sinistro |
| Diminuisci aspirazione* | R3 | Pressione analogico destro |
| Aspirazione Max+* | Croce ↓ | Croce ↓ |

\* Sperimentale: solo voce 8, a robot armato ma fermo. I tasti Xbox indicano le equivalenze della mappatura SDL, non una compatibilità già testata.

Rilasciando i grilletti e centrando l'analogico, il robot si ferma senza disarmarsi. Con entrambi i grilletti rilasciati puoi ruotare sul posto. Premendoli contemporaneamente il movimento si ferma. La velocità è limitata a 0,12 m/s. La perdita del focus, del controller o del video disarma la guida manuale, ma non interrompe intenzionalmente il ritorno alla base o la pulizia localizzata autonoma. Cerchio / B o Spazio arrestano esplicitamente le attività avviate dal client.

Triangolo / Y arresta subito la guida manuale e disarma RC; tienilo premuto per 3 secondi per richiedere il ritorno alla base oppure continua a premere lo stesso tasto per 6 secondi per aggiungere uno svuotamento del contenitore. Rilasciandolo prima dei 3 secondi il robot rimane fermo; tra 3 e 6 secondi viene richiesto solo il rientro. Il client deve rimanere aperto fino all’invio del comando di svuotamento, che richiede uno stato aggiornato di docking e può essere rifiutato dal firmware. Cerchio/B o Spazio annulla lo svuotamento in attesa e richiede lo stop. Un ciclo automatico già in corso non viene duplicato. La correzione dell’acceleratore predefinita è stata provata sul Qrevo Edge 2; le modalità di movimento alternative sono solo diagnostiche.

Tastiera: `M` mostra/nascondi mappa, `Tab` cambia layout, `+` / `-` dimensione, `F5` aggiorna, `Spazio` stop, `Esc` chiudi. Se il touchpad non viene riconosciuto, usa SHARE/Create, View/Back oppure M. Premi F8 e poi il touchpad per apprendere il pulsante, se il driver lo espone. Il divisore della mappa affiancata è anche trascinabile con il mouse.

## Audio bidirezionale (sperimentale)

Nelle modalità FPV e telecamera l'audio viene negoziato tramite WebRTC. Tieni premuto L1/LB (o T) per parlare, premi la croce su (o U) per attivare/disattivare l'ascolto. In modalità solo telecamera usa T e U. Il microfono del PC viene aperto solo durante la pressione, si chiude al rilascio o alla perdita del focus; l'ascolto viene temporaneamente silenziato durante la conversazione per ridurre il feedback. Non viene registrato audio su disco.

La voce 18 configura i dispositivi, il volume PC e facoltativamente il volume conversazione sul robot. La voce 19 modifica il volume generale del robot, non specificamente gli avvisi della telecamera. Gli avvisi di privacy del firmware rimangono invariati. Se l'audio non funziona, prova le voci 20/21 o `-NoAudio`. L'audio dell'Edge 2 resta da verificare fisicamente. Usa cuffie per evitare feedback.

## Anteprime dell'interfaccia

| Mappa affiancata | Collisione direzionale |
|---|---|
| ![Mockup mappa affiancata](docs/mockups/02-fpv-side.png) | ![Mockup collisione](docs/mockups/03-collision.png) |

Le immagini sono mockup illustrativi, non screenshot reali. La guida si avvia con la minimappa HUD al 20% (secondo livello). HUD e mappa affiancata sono ridimensionabili indipendentemente dal 15% al 55%, a intervalli del 5%. La mappa si aggiorna indicativamente ogni cinque secondi durante le attività; il polling periodico viene sospeso alla base o quando è nascosta. Disponibilità e frequenza effettiva dipendono dal firmware e dalla rete. Collisioni molto rapide possono sfuggire al polling.

## Sola aspirazione e sgancio mop

Per la sola aspirazione usa la voce 5 o 6. Per sganciare automaticamente i mop, abilita la relativa funzione nell'app ufficiale su un robot compatibile e posizionalo sulla base. Seleziona la voce 7, rimani accanto al robot e digita `DETACH`. Il programma avvia una pulizia ordinaria in sola aspirazione, lasciando al firmware la gestione del meccanismo. Premi INVIO quando il robot è uscito dalla base senza mop (Q/Esc annulla; timeout indicativo 60 secondi più latenza delle richieste). Non tirare i mop con i motori in movimento.

**Regolazione sperimentale dell'aspirazione:** la voce 8 può modificare il preset configurato, ma nelle prove sull'Edge 2 la turbina non ha seguito il preset richiesto durante la guida RC, nemmeno con i mop sganciati. Non è un controllo manuale verificato della potenza. Le voci 1 e 5 disabilitano la regolazione sperimentale. La pulizia localizzata è autonoma. Ripristina le normali impostazioni di pulizia dall'app ufficiale se necessario.

## Risoluzione problemi

- **Installazione:** usa la voce 16. Se WinGet non è disponibile, installa Python 3.12 o 3.13 x64 classico da [python.org](https://www.python.org/downloads/windows/). Evita Python del Microsoft Store, che può causare errori di autorizzazione del watchdog.
- **Niente video:** prova prima la voce 2. Chiudi la telecamera dell'app ufficiale e ogni istanza go2rtc avviata separatamente. Le porte locali 1984, 8554 e 8555 devono essere libere; non esporle a Internet.
- **Controller non rilevato:** prova USB e verifica il dispositivo con `joy.cpl`. Deve essere riconosciuto come gamepad da SDL: un joystick generico o un controller senza mappatura potrebbe non funzionare. Evita emulatori concorrenti.
- **Sessione o PIN:** usa la voce 13 solo se la sessione non è più valida e la voce 14 se il PIN è cambiato. Un timeout di rete non indica necessariamente credenziali errate.
- **Crash o sessione remota ancora attiva:** consulta la cartella `logs`. Se la disconnessione non è confermata, usa l'app ufficiale o i controlli fisici per fermare il robot. Non avviare altre sessioni durante il recupero. Perdita della rete, spegnimento del PC o terminazione del watchdog possono impedire la chiusura remota.

Tieni il robot a vista durante la guida. Video, avvisi collisione e recupero automatico non sostituiscono la supervisione. Controlla che i log non contengano dati privati prima di condividerli.

## Dettagli tecnici

Il progetto utilizza python-roborock, pygame-ce/SDL, aiortc e go2rtc. I comandi privilegiano la LAN quando supportata, con fallback cloud; la mappa utilizza MQTT e il video WebRTC (P2P o relay). Il cloud ufficiale rimane disponibile. Sessione e PIN sono cifrati in `%LOCALAPPDATA%\RoborockFPV\session.dpapi`; password e codici OTP email non vengono salvati.

Per utenti avanzati, dalla cartella del progetto:

```powershell
.\Run.ps1 drive -LiveMap -DisableSuction
.\Run.ps1 video
.\Run.ps1 map
.\Run.ps1 inspect
.\Run.ps1 drive -LiveMap -VacuumOnly -ExperimentalSuction
```

Utilizza sempre `Start.bat` o `Run.ps1` per mantenere la protezione del watchdog. Per aggiornare, estrai l'ultima release GitHub in una nuova cartella e chiudi prima eventuali istanze precedenti. Le sessioni salvate seguono l'utente Windows. Consulta le [note di validazione](docs/VALIDATION.md) per i test software, che non garantiscono la compatibilità hardware.

Progetto della community, non affiliato a Roborock o ai produttori di controller. Progetti upstream: [python-roborock](https://github.com/Python-roborock/python-roborock), [go2rtc](https://github.com/AlexxIT/go2rtc), [pygame-ce](https://pyga.me/), [aiortc](https://github.com/aiortc/aiortc). Le dipendenze di terze parti mantengono le rispettive licenze.
