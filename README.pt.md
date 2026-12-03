<!-- markdownlint-disable-next-line MD041 -->
[English](README.md) | [العربية](README.ar.md) | [简体中文](README.zh.md) | [Deutsch](README.de.md) | [Русский](README.ru.md) | [Français](README.fr.md) | [Türkçe](README.tr.md) | [Español](README.es.md) | [Italiano](README.it.md) | **Português** | [日本語](README.ja.md) | [한국어](README.ko.md)

# Klipper para a Ender 3 V3 SE com o ecrã original

Klipper com suporte completo para o ecrã original da Creality Ender 3 V3 SE, sem alterações de
hardware. Uma interface redesenhada em 12 idiomas, um menu de ferramentas ao estilo do Fluidd e uma
ligação ao ecrã rápida e cadenciada.
Fork de [jpcurti/ender3-v3-se-klipper-with-display](https://github.com/jpcurti/ender3-v3-se-klipper-with-display).
Site: [24bit192khz.github.io/ender3-v3-se-klipper-with-display](https://24bit192khz.github.io/ender3-v3-se-klipper-with-display/pt/)

![O ecrã durante uma impressão, gerado a partir da saída do controlador](e3v3se_docs/images/demo-pt.gif)

*Gerado a partir da saída real do controlador pelo modelo do ecrã do ambiente de testes; uma gravação com câmara virá depois.*

## Instalação

Linux (Debian, Ubuntu, Raspberry Pi OS, Armbian) e Proxmox:

```sh
curl -fsSL 24bit192khz.github.io/e3v3se|bash
```

Sem `curl` (Debian ou Ubuntu mínimo)? Instale-o primeiro: `sudo apt install curl`.

Windows 10/11 (PowerShell como administrador):

```powershell
irm 24bit192khz.github.io/e3v3se/w|iex
```

O comando encontra a impressora no USB e verifica o que está a executar:

- Klipper numa placa C13: o firmware da placa é atualizado por USB (escrito no cartão microSD da
  impressora, seguido de um desligar e ligar).
- Firmware da Creality, ou placa C14: o ficheiro do firmware é preparado e são mostrados os passos com o
  cartão microSD; a instalação continua quando a placa responder com Klipper.
- Nada no USB: indica o que verificar (alimentação, cabo de dados, porta).

Depois instala o Klipper (este fork), o Moonraker e o Fluidd, grava o ficheiro do ecrã no seu idioma
(cerca de 18 minutos) e verifica a impressora, os serviços e a ligação ao ecrã. Depois, o Fluidd fica em
`http://<host>/`.

Para atualizar, execute o mesmo comando novamente. No próprio computador, `e3v3se update` faz o mesmo e
`e3v3se check` executa as verificações. Se o Klipper não arrancar depois de uma atualização, a versão
anterior é reposta.

- Debian, Ubuntu, Raspberry Pi OS, Armbian: instalação direta. Uma instalação existente do Klipper (por
  exemplo, do KIAUH) passa a usar este repositório; o `printer.cfg` existente é mantido.
- Servidor Proxmox VE: um contentor Debian com a porta USB da impressora; o comando atualiza-o da
  próxima vez.
- Windows: WSL2 com Debian; o usbipd-win reencaminha a porta USB da impressora. O Windows pede um
  reinício; depois, execute o comando novamente.
- Outros sistemas (outras distribuições Linux, macOS, BSD) não são suportados. Um Raspberry Pi com
  Raspberry Pi OS Lite é o anfitrião mais simples.

Opções: `E3V3SE_LANG=pt` (idioma do ecrã), `E3V3SE_SCREEN=skip`, `E3V3SE_FIRMWARE=skip`,
`E3V3SE_NO_PRINTER=1`, por exemplo `curl -fsSL 24bit192khz.github.io/e3v3se|E3V3SE_LANG=pt bash`.
Scripts: [scripts/e3v3se](scripts/e3v3se).

## Funcionalidades

- Páginas inicial, de impressão e de pré-visualização de ficheiro redesenhadas, com a miniatura do
  fatiador, o tempo, o filamento e os dados das camadas
- Pré-visualização da camada atual durante a impressão; uma página de objetos para cancelar peças
  individuais (exclude object)
- Menu «Mais»: ventoinhas, ajuste de velocidade, fluxo, pressure advance e retração, malha 3D da mesa,
  timelapse, histórico de impressão, consola, informações do sistema
- Inglês mais um destes idiomas: árabe (da direita para a esquerda), chinês, alemão, russo, francês,
  turco, espanhol, italiano, português, japonês, coreano. O idioma é perguntado uma vez no primeiro
  arranque e fica memorizado
- Ecrã de arranque no mesmo estilo em vez da onda azul da Creality
- Páginas desenhadas a partir de imagens guardadas no ecrã e cadenciadas pelas respostas do próprio
  ecrã: sem páginas incompletas nem intermitências
- Ligação ao ecrã a 230400 baud, negociada em cada arranque; recupera sozinha após uma falha de energia
- Funciona também com o ficheiro de ecrã da Creality e o firmware original da placa, mas mais devagar

## Firmware da placa

Transfira-o na [página de versões](https://github.com/24bit192kHz/ender3-v3-se-klipper-with-display/releases).
A versão da placa aparece no firmware original em `Control > Info > Hardware version` ou na etiqueta da
placa principal.

| Placa | MCU | Ficheiro | Local no cartão SD |
| --- | --- | --- | --- |
| CR4NS200320C13 | STM32F103, bootloader de 28 KiB | `klipper-c13.bin` | raiz do cartão |
| CR4NS200320C14 | STM32F401, bootloader de 64 KiB | `klipper-c14.bin` | pasta `STM32F4_UPDATE` |

Mude o nome do ficheiro para um nome que a placa nunca tenha gravado (por exemplo,
`fw-20261202.bin`), copie-o para um cartão microSD em FAT32, insira o cartão e ligue a impressora. A
gravação demora cerca de um minuto.

Por USB (C13), com um cartão microSD em FAT32 deixado na impressora:

```sh
sudo systemctl stop klipper
~/klipper/scripts/flash-sdcard.sh -f klipper-c13.bin /dev/serial/by-id/usb-1a86_USB_Serial-if00-port0 creality-ender3-v3-se-c13
```

Depois desligue e volte a ligar a impressora e execute `sudo systemctl start klipper`.

Este firmware aumenta o buffer da ponte do ecrã de 192 para 255 bytes e comunica o tamanho ao Klipper,
que passa a usar o ecrã à velocidade máxima. Para o compilar: `make menuconfig` com
`test/configs/displayv3se.config` (C13) ou `test/configs/displayv3se-c14.config` (C14).

## Ficheiro do ecrã

As páginas redesenhadas precisam de um ficheiro de ecrã da versão, um por cada segundo idioma:
`tjc-ar.tft`, `tjc-zh.tft`, `tjc-de.tft`, `tjc-ru.tft`, `tjc-fr.tft`, `tjc-tr.tft`, `tjc-es.tft`,
`tjc-it.tft`, `tjc-pt.tft`, `tjc-ja.tft`, `tjc-ko.tft`. Cada um contém o inglês, esse idioma e as
etiquetas próprias da Creality para ele. Grave-o a partir do Klipper com a impressora parada (cerca de
18 minutos):

```
DISPLAY_FLASH FILE=~/printer_data/config/tjc-pt.tft
```

ou copie-o como `TJC_SET/tjc.tft` para um cartão microSD na ranhura do ecrã. Depois defina
`custom_tft: True` e `custom_tft_language`. O ficheiro de ecrã oficial da Creality repõe o aspeto
original. Para gerar o ficheiro, consulte [scripts/e3v3se_tft](scripts/e3v3se_tft).

## Configuração

```ini
[e3v3se_display]
custom_tft: True
custom_tft_language: portuguese

[save_variables]
filename: ~/printer_data/config/variables.cfg
```

| Opção | Predefinição | Descrição |
| --- | --- | --- |
| `custom_tft` | `False` | Usar as páginas guardadas no ficheiro de ecrã personalizado |
| `custom_tft_language` | `arabic` | Segundo idioma do ficheiro de ecrã gravado: arabic, chinese, german, russian, french, turkish, spanish, italian, portuguese, japanese, korean |
| `fast_baud` | `230400` com este firmware | Velocidade da ligação ao ecrã; `0` mantém 115200 |
| `bridge_query_time` | `0.005` | Com que frequência a placa reencaminha as respostas do ecrã, em segundos |
| `bridge_buffer` | lido da placa | Apenas para compilações de 255 bytes que não comunicam o tamanho |
| `language` | `english` | Idioma do ficheiro de ecrã da Creality (sem `custom_tft`) |
| `logging` | `False` | Registo detalhado da ligação ao ecrã |

`[save_variables]` guarda o idioma escolhido e a velocidade da ligação. Macros de menu: secções
`[e3v3se_display MACRO1]` com `label`, `gcode` e `icon` opcional; aparecem em `Diversos` e
`Mais > Macros`.

Comandos: `DISPLAY_LANGUAGE LANG=en|<código do idioma>|ask`, `DISPLAY_FLASH FILE=`,
`DISPLAY_SHOW PAGE=` (desenha uma página sem premir teclas), `DISPLAY_TX` (estatísticas da ligação),
`DISPLAY_REDRAW`.

Macros de impressão (`e3v3se-macros.cfg`, adicionadas pelo instalador). G-code inicial no fatiador:

```
PRINT_START BED=[bed_temperature_initial_layer_single] EXTRUDER=[nozzle_temperature_initial_layer]
```

G-code final: `PRINT_END`. `PRINT_START` mede o desvio Z com o sensor PRTouch como o firmware da Creality (`variable_auto_z_offset: 0` desliga isso), faz o home, aquece, mede a malha da mesa na área de impressão e purga ao lado; ative a etiquetagem de objetos (label objects) no fatiador. Também `LOAD_FILAMENT`, `UNLOAD_FILAMENT`, `M600`, `PID_EXTRUDER`, `PID_BED`; `PAUSE`, `RESUME` e `CANCEL_PRINT` vêm das macros de cliente do Fluidd.

## Desempenho

Tempo mediano entre o pedido e a página completamente desenhada, medido no ecrã (placa C13, este
firmware, 230400 baud, ficheiro de ecrã personalizado):

| Página | Tempo |
| --- | --- |
| Objetos | 61 ms |
| Sistema | 72 ms |
| Início | 75 ms |
| Mais | 82 ms |
| Impressão, pré-visualização de ficheiro | 91-93 ms |
| Macros | 129 ms |
| Histórico | 154 ms |
| Malha da mesa (3D) | 169 ms |

Com o firmware original da placa e o ficheiro de ecrã da Creality, as páginas demoram 0,2-0,7 s.
Durante a impressão, o tráfego para o ecrã é limitado a 40 bytes a cada 10 ms para não interferir com
os comandos de movimento.

## O que foi testado

| Parte | Estado |
| --- | --- |
| Controlador do ecrã, ficheiro do ecrã, ligação a 230400, recuperação após falha de energia | Numa impressora com placa C13 e o firmware da versão |
| `klipper-c13.bin` | v2026.12.3 (Klipper v0.14.0) instalada por USB pelo instalador, com um único desligar e ligar; o driver lê o tamanho do buffer da placa |
| Atualização do ficheiro do ecrã (`DISPLAY_FLASH`) | Gravado com a ligação a 230400; ficheiros em árabe e russo verificados no ecrã |
| Firmware original | A mesma impressora com o buffer grande desativado por software |
| `klipper-c14.bin` | Compilado a partir deste código e verificado sem impressora; ainda não gravado numa placa C14 |
| Instalador, deteção da impressora | Klipper e o Marlin de fábrica distinguidos por USB; placa C13 reconhecida; uma porta ocupada ou uma impressora que não responde dá um aviso claro |
| Instalador, Proxmox | Contentor Debian 13 novo: Klipper, Moonraker, Fluidd, ficheiro do ecrã e verificações; voltar a correr a linha atualizou o mesmo contentor |
| Instalador, atualização do firmware | Firmware Klipper antigo de uma C13 substituído por USB (sem retirar o cartão) depois de desligar e ligar; com o Marlin de fábrica o instalador mostra os passos com o cartão microSD |
| Macros de impressão, desvio Z com PRTouch | Desvio Z medido pelo PRTouch na impressora (duas leituras a 0,01 mm); as macros correram no modo de teste sem impressora do Klipper (início, purga, troca de filamento, fim); ainda sem impressão real com elas |
| Instalador, instalações existentes | Uma instalação jpcurti com ficheiros copiados à mão passou para este fork, e uma instalação do instalador anterior foi atualizada; macros próprias e printer.cfg mantidos |
| Instalador, computadores Linux | Contentores novos com Debian 12 e 13, Ubuntu 22.04 e 24.04 (como root e como utilizador normal); voltar a correr a linha atualizou-os |
| Instalador, Windows | Windows 11 24H2 e tiny11 (instalações novas sem impressora) com a primeira versão do instalador para Windows; ao Windows 10 anterior à compilação 19044.2311 é pedida uma atualização. A versão atual ainda não foi testada de novo no Windows |
| Outros sistemas | Fedora, Arch e Alpine param com «não suportado» antes de transferir o que quer que seja |

O feedback é bem-vindo nas issues.

## Desenvolvimento

- Testes offline num modelo do ecrã ao nível do píxel: `test/e3v3se_display/run_all.sh`
- Gerador do ficheiro do ecrã e traduções: [scripts/e3v3se_tft](scripts/e3v3se_tft)
- GIF de demonstração e site: [scripts/e3v3se_site](scripts/e3v3se_site)
- Controlador do ecrã: `klippy/extras/e3v3se_display.py`, `TJC3224.py`, `fl_more.py`, `rd_job.py`, `rd_layers.py`
- Notas para colaboradores e agentes de programação: [AGENTS.md](AGENTS.md)

## Créditos e licença

Baseado no [Klipper](https://www.klipper3d.org/), no [suporte de ecrã de jpcurti](https://github.com/jpcurti/ender3-v3-se-klipper-with-display),
na ponte série de E4ST2W3ST e na [configuração de impressora de 0xD34D](https://github.com/0xD34D/ender3-v3-se-klipper-config).
GPLv3, consulte [COPYING](COPYING). O gerador do ficheiro do ecrã usa o código do formato TJC de
naedioba, Clark Scheff e Max Zuidberg (GPLv3) e os tipos de letra IBM Plex Sans (SIL Open Font License
1.1; os subconjuntos chinês, japonês e coreano foram renomeados E3V3SE Sans, como a licença exige). O
ficheiro de ecrã personalizado contém o programa e os tipos de letra de ecrã da Creality sem alterações.
As traduções são bem-vindas como pull requests.
