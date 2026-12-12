# Roborock FPV Controller

[English](README.md) · **Italiano**

Guida il tuo Roborock dal PC con un controller DualShock 4 della PlayStation 4, video in diretta, planimetria live e minimappa in stile videogioco. Non servono Home Assistant, emulatori Android, firmware modificati o root.

![FPV con minimappa HUD — mockup illustrativo](docs/mockups/01-fpv-hud.png)

> Progetto sperimentale indipendente, non affiliato a Roborock o Sony. Il modello utilizzato per lo sviluppo e le prove è il Qrevo Edge 2. Gli altri modelli non sono confermati. **Questa release è per Windows 10/11 x64.**

## Installazione e primo avvio (senza comandi)

1. Scarica lo ZIP della release ed **estrai tutto** in una cartella scrivibile (es. `Documenti\Roborock-FPV`). Non aprire i file direttamente dentro lo ZIP e non spostare Start.bat fuori dalla cartella.
2. Fai doppio clic su `Start.bat` e scegli 16 (installazione/riparazione) oppure scegli direttamente una modalità: se necessario partirà l’installazione. Cerca Python 3.12/3.13 classico a 64 bit oppure installa Python 3.12 tramite WinGet, crea un ambiente isolato `.venv`, installa le dipendenze e scarica go2rtc v1.10.0 dalla release ufficiale GitHub. Verifica lo SHA-256 dell'archivio pubblicato da GitHub. Serve Internet. Se Windows mostra una richiesta di installazione, approva soltanto l'installazione Python prevista.
3. Collega il DualShock 4 tramite USB, oppure abbinalo via Bluetooth tenendo premuti PS + SHARE finché il LED lampeggia e aggiungendo il dispositivo nelle impostazioni Windows. Per la prima prova è preferibile USB.
4. Scegli 4 (informazioni robot). Inserisci l'email dell'account Roborock e il codice che ricevi via email. Se necessario, seleziona il robot. Deve essere già configurato nell'app ufficiale Roborock.
5. Nell'app abilita la visione remota e configura il PIN/pattern di sicurezza della telecamera. Chiudi la visualizzazione live dell'app. Scegli 2 (solo telecamera) e verifica il video. Inserisci il **PIN già impostato sulla telecamera**, non il codice email.
6. Fai uscire il robot dalla base usando i controlli ufficiali e termina le eventuali pulizie. Tienilo a vista, su un pavimento piano e libero. Chiudi il controllo remoto dell'app e scegli 1 (guida FPV). Digita `DRIVE` quando richiesto. Con sterzo e grilletti a riposo, premi una volta R1 per armare. Inizia a bassa velocità.

Agli avvii successivi vengono riutilizzati la sessione account e il PIN cifrati. Non devi aprire go2rtc manualmente. ESC o chiusura della finestra rilasciano le sessioni; il watchdog tenta il recupero in caso di crash.

### PIN grafico

Se l'app usa un pattern 3×3, converti i punti in numeri nell'ordine in cui tracci il pattern esistente, senza spazi:

```text
  1   2   3
  4   5   6
  7   8   9
```

Non condividere il pattern con nessuno. Se lo cambi, scegli 14 (reimposta PIN telecamera). Un errore di rete non indica necessariamente PIN errato.

## Menu unico

Apri `Start.bat` e digita il numero della funzione. Il menu seleziona la lingua di Windows e permette di cambiarla con la voce 17. Dopo la chiusura di una modalità, premi INVIO per tornare al menu.

| Voce | Funzione |
|---|---|
| 1 | Guida FPV + mappa live (consigliata; regolazione sperimentale aspirazione disabilitata) |
| 2 | Solo telecamera |
| 3 | Solo mappa live, senza movimento |
| 4 | Informazioni e stato del robot |
| 5 | FPV sola aspirazione, senza regolazione sperimentale turbina |
| 6 | Imposta sola aspirazione senza avviare pulizie |
| 7 | Sgancio mop dalla base, supervisionato |
| 8 | FPV con regolazione sperimentale aspirazione |
| 9 | FPV con log diagnostici, senza regolazione sperimentale turbina |
| 10 | Test collisioni a robot fermo |
| 11 | Test sperimentale aspirazione |
| 12 | Seleziona un altro robot |
| 13 | Nuova autenticazione |
| 14 | Reimposta PIN telecamera |
| 15 | Cancella sessione e PIN locali (richiede conferma) |
| 16 | Installa / ripara dipendenze |
| 17 | Cambia lingua del menu |
| 0 | Esci |

Le modalità utilizzano `Run.ps1` e il watchdog. Alla prima selezione l'installazione parte automaticamente se mancano i prerequisiti; la voce 16 permette di ripeterla manualmente. La voce 1 mantiene guida, video, minimappa, avvisi collisione, ritorno alla base e pulizia localizzata; non promette il controllo della potenza effettiva di aspirazione.

## Comandi DualShock 4

| Tasto | Funzione |
|---|---|
| R1 | Toggle armo/disarmo. |
| R2 | Acceleratore proporzionale alla pressione. |
| L2 | Retromarcia proporzionale. |
| Analogico sinistro (orizzontale) | Sterzata proporzionale; rotazione sul posto senza grilletti. |
| Cerchio | Stop RC o annulla attività autonoma avviata dal client. |
| Triangolo, 3 secondi | Esce da RC e torna autonomamente alla base. |
| X, 3 secondi | Esce da RC e avvia pulizia localizzata autonoma (se supportata). |
| Touchpad / SHARE | Mostra/nascondi mappa. |
| OPTIONS | Alterna mappa affiancata e minimappa HUD. |
| Croce direzionale ← / → | Riduce/aumenta mappa, dal 15% al 55% a step del 5%. |
| L3 / R3 | Aumenta/diminuisce preset aspirazione (sperimentale, RC fermo; voce 8). |
| Croce direzionale ↓ | Boost Max+ (sperimentale, RC fermo; voce 8). |

Rilasciando tutti i comandi il robot si ferma ma rimane armato. Premendo entrambi i grilletti il movimento si ferma. Velocità massima limitata a 0,12 m/s. La guida si disarma se perde focus, video o controller. Il ritorno alla base e la pulizia localizzata autonoma non vengono interrotti per la sola perdita di focus, controller o video; Cerchio/Spazio annullano esplicitamente le attività avviate dal client. Video, avvisi collisione e watchdog non sostituiscono la supervisione fisica.

Tastiera: `M` mostra/nascondi, `Tab` cambia HUD, `+`/`-` dimensione, `F5` aggiorna, `Spazio` stop, `Esc` chiudi. `F8` seguito dal clic fisico sul touchpad permette di apprendere il pulsante grezzo se SDL lo espone; altrimenti usa SHARE/M. Puoi trascinare il divisore della mappa affiancata con il mouse. HUD e affiancata hanno dimensioni indipendenti durante la sessione.

## Anteprime interfaccia

Le immagini sono **mockup illustrativi**, non screenshot reali. Video, planimetria, posizione e telemetria sono fittizi; il layout riprende l'interfaccia SDL del programma.

| Mappa affiancata | Collisione direzionale |
|---|---|
| ![Mockup mappa affiancata](docs/mockups/02-fpv-side.png) | ![Mockup collisione](docs/mockups/03-collision.png) |

Mappa: aggiornamento indicativo ogni 5 secondi durante le attività, in funzione dei tempi di risposta; backoff su errori. Alla base viene sospeso il polling della mappa dopo un ultimo aggiornamento, mantenendo controlli leggeri dello stato. Nascondendo la mappa si sospendono le richieste. La modalità sola mappa può monitorare la pulizia autonoma senza inviare comandi di movimento. Posizione disponibile solo se fornita dal robot.

Collisioni: il Qrevo Edge 2 è stato osservato esporre `adbumper_status` con indici sinistra/centro/destra. Il bordo rosso indica il lato colpito e sfuma entro 750 ms dall'ultima rilevazione; vibrazione del controller se supportata. Urti molto rapidi possono sfuggire al polling. Un ostacolo rilevato non equivale necessariamente a un urto.

## Sola aspirazione, sgancio mop e limiti della turbina

1. Nell'app ufficiale abilita lo sgancio automatico dei mop, se supportato, e seleziona sola aspirazione. Per lo sgancio il robot deve essere sulla base.
2. Chiudi altre modalità FPV e scegli 7 (sgancia mop). Digita `DETACH` soltanto quando sei accanto al robot e pronto a vederlo muovere. Il programma imposta acqua disattivata (`200`) e avvia una breve pulizia ordinaria, lasciando al firmware lo sgancio dei mop. Appena il robot è uscito dalla base lasciando fisicamente i mop, premi INVIO per arrestarlo. Q/ESC annullano; timeout circa 60 secondi più latenza delle richieste. Non viene comandato direttamente il meccanismo di sgancio. Se non funziona, usa l'app ufficiale. Non tirare i mop con motori in movimento.
3. Scegli 8 (FPV con aspirazione sperimentale) con il robot fermo e fuori dalla base. Con RC armato ma robot fermo, L3/R3/croce giù selezionano Quiet, Balanced, Turbo, Max o Max+. Il programma verifica prima la configurazione di sola aspirazione.

**Limite noto:** durante le prove sul Qrevo Edge 2 i preset sono stati accettati e `fan_power` è cambiato anche con mop sganciati, ma il regime fisico della turbina non ha seguito i preset richiesti. Non esiste ancora un override verificato della potenza durante RC. Il firmware potrebbe usare un regime fisso. I controlli sono sperimentali; la conferma del preset non è prova di aspirazione effettiva. La pulizia localizzata è autonoma. Usa la voce 1 o 5 per evitare la regolazione sperimentale. I preset di pulizia rimangono salvati sul robot: ripristina aspirazione/lavaggio nell'app quando desideri.

## Risoluzione problemi

- **Installazione fallita:** chiudi FPV e go2rtc, controlla Internet, scegli 16 nel menu. Se manca WinGet, installa Python 3.12/3.13 x64 classico da [python.org](https://www.python.org/downloads/windows/) e riprova. Evita Python del Microsoft Store: può causare `PermissionError` con i Windows Job Object.
- **Niente video:** prova prima la voce 2 (solo telecamera). Chiudi la live view del telefono e ogni go2rtc avviato manualmente. Le porte locali 1984, 8554 e 8555 devono essere libere; non esporle a Internet. Resetta il PIN solo se realmente cambiato. Se manca go2rtc, ripeti l'installazione.
- **Controller non rilevato:** prova USB, usa `joy.cpl` per verificarlo in Windows, evita emulatori concorrenti se possibile. Mantieni la finestra FPV attiva durante la guida.
- **Errore watchdog o crash:** consulta `logs`. Se il rilascio remoto non è confermato, arresta il robot tramite app ufficiale o controlli fisici. Non aprire un'altra sessione durante il recupero. Perdita rete, spegnimento PC o terminazione anche del watchdog possono impedire la chiusura remota.
- **Mappa non cambia:** disponibilità e frequenza dipendono da firmware e rete. F5 richiede aggiornamento. La mappa da sola non avvia pulizie.
- **Problemi account:** scegli 13 (nuova autenticazione) solo se la sessione salvata è scaduta/revocata. Un timeout da solo non richiede un nuovo login.
- **Log diagnostici:** `logs/runtime-*.log`, `logs/watchdog-*.log`, `logs/collision-*.jsonl`. Controllali prima di condividerli: la redazione automatica non garantisce di rimuovere tutti i dati sensibili.

## Sistemi supportati e architettura

Windows 10/11 x64, CPython 3.12/3.13 classico, Internet, account/robot compatibile, modello con telecamera per FPV e controller riconosciuto da SDL. Cartella scrivibile. Non servono normalmente privilegi amministrativi. Le dipendenze vengono installate nell'ambiente locale, non globalmente.

**Linux e macOS non sono supportati da questa release.** Il salvataggio credenziali usa DPAPI, il recupero usa Windows Job Object e `msvcrt`, il gestore video avvia `go2rtc.exe`. Python, pygame-ce, aiortc e go2rtc sono multipiattaforma, ma per un porting corretto serve sostituire storage sicuro e supervisione dei processi/sessioni. Non aggirare il watchdog avviando `fpv.py` direttamente.

Connessione ibrida: LAN quando supportata, fallback cloud della libreria python-roborock; mappe tramite il percorso MQTT della libreria, video tramite go2rtc/WebRTC (P2P o relay in funzione della negoziazione). Mantieni il cloud ufficiale attivo. Sessione e PIN sono cifrati per utente Windows in `%LOCALAPPDATA%\RoborockFPV\session.dpapi`; non vengono memorizzati OTP email o password account. Il watchdog mantiene i journal di recupero nello stesso profilo. La release non contiene dati personali.

## Comandi PowerShell per utenti tecnici

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File .\Install.ps1
.\Run.ps1 drive -LiveMap -DisableSuction
.\Run.ps1 drive -LiveMap -VacuumOnly -DisableSuction
.\Run.ps1 drive -LiveMap -VacuumOnly -ExperimentalSuction
.\Run.ps1 drive -LiveMap -CollisionDebug -DisableSuction
.\Run.ps1 map
.\Run.ps1 video
.\Run.ps1 inspect
.\Run.ps1 vacuum-only -DetachMops
```

Usa sempre `Run.ps1` o `Start.bat`, non avviare `fpv.py` saltando `supervisor.py`. Per aggiornare puoi estrarre la release in una nuova cartella: sessione DPAPI e PIN seguono l'utente Windows. Chiudi prima la vecchia istanza. La voce 16 del menu riscarica la versione fissata di go2rtc. Test sorgenti inclusi ([validazione](docs/VALIDATION.md)); le simulazioni non provano il funzionamento hardware o delle API native Windows.

Progetti upstream: [python-roborock](https://github.com/Python-roborock/python-roborock), [go2rtc v1.10.0](https://github.com/AlexxIT/go2rtc/releases/tag/v1.10.0), [pygame-ce](https://pyga.me/), [aiortc](https://github.com/aiortc/aiortc). Le dipendenze di terze parti mantengono le proprie licenze. Non è stata assegnata una licenza al codice di questo progetto: il maintainer dovrà sceglierla prima di pubblicarlo come open source.
