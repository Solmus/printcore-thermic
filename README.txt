Printcore Thermic 1.5

Converte etiquetas Zebra ZPL em PDF/PNG e imprime em impressoras térmicas, por CUPS ou Bluetooth. A conversão é feita no próprio computador, sem internet. Antes chamado de Zpl Print.

Novidades da 1.5

- Abre PDF e NF-e (XML, DANFE Simplificado) com pré-visualização ajustada à etiqueta.
- Botão Imprimir BT envia direto para a última impressora.
- Imprimir agora se chama Imprimir USB.
- Tutorial de pareamento Bluetooth disponível na tela principal do app (Tutorial BT) e no README.
- Instalador .deb assinado (Debian/Ubuntu/Mint).

Novidades da 1.4

- Novo nome: Printcore Thermic (antes Zpl Print).
- Impressão por Bluetooth clássico (SPP), com procura e pareamento pelo app.
- Janela de Bluetooth com o tema do app, imagem comprimida e conexão mantida por 60 s.

Instalação (Linux)

1) Pacote .deb assinado (recomendado)

Baixe o instalador e os arquivos de verificação na página de releases:
https://github.com/Solmus/printcore-thermic/releases/latest

Verificar a assinatura (opcional):
  gpg --import printcore-thermic-signing-key.asc
  gpg --verify printcore-thermic_1.5_all.deb.asc printcore-thermic_1.5_all.deb
  sha256sum -c SHA256SUMS

Instalar:
  sudo apt install ./printcore-thermic_1.5_all.deb

O .deb já inclui as dependências GTK3/WebKitGTK, PyGObject, Pillow e BlueZ.
Abra pelo menu do sistema ou execute printcore-thermic.
Para remover: sudo apt remove printcore-thermic.

2) A partir do código-fonte

  git clone https://github.com/Solmus/printcore-thermic.git printcore-thermic
  cd printcore-thermic
  sudo ./install.sh --with-deps

Sem sudo, o app é instalado em ~/.local; nesse caso, instale antes as dependências: GTK3, WebKitGTK 4.x, PyGObject, pycairo, Pillow e BlueZ.

Para remover: sudo ./desinstalar.sh (ou sem sudo, se instalou assim).

3) Gerar o .deb localmente

  ./packaging/build-deb.sh
  GPG_KEY=SEU_KEYID ./packaging/build-deb.sh
  ./packaging/build-deb.sh --no-sign   (apenas para testes)

Quem tinha o Zpl Print deve desinstalá-lo com o desinstalar.sh da versão antiga. As preferências não são migradas.

Uso

1. Cole o código ZPL ou importe .txt, .zip, .pdf ou .xml (NF-e).
2. Ajuste densidade, largura, altura e rotação.
3. Clique em Imprimir USB (CUPS) ou Imprimir BT.

Pareamento Bluetooth

A impressora precisa aceitar TSPL e Bluetooth clássico (SPP). Faça o pareamento uma vez; depois o app envia as etiquetas direto para ela. O mesmo tutorial está no app pelo botão Tutorial BT e no arquivo "Orientações de pareamento Bluetooth.txt".

1. Prepare o sistema:
  sudo apt install bluez python3-pil
  sudo systemctl enable --now bluetooth

2. Descubra o endereço MAC da impressora. Ligue-a e execute bluetoothctl:
  power on
  agent KeyboardDisplay
  default-agent
  scan on
Aguarde aparecer, por exemplo: Device AA:BB:CC:DD:EE:FF BlueTooth Printer
Anote o MAC e troque-o pelo endereço real da sua impressora nos comandos abaixo.

3. Pareie e confie na impressora (ainda no bluetoothctl):
  pair AA:BB:CC:DD:EE:FF
  trust AA:BB:CC:DD:EE:FF
  scan off
  quit
Se pedir PIN, tente 0000 ou 1234. Aguarde "Pairing successful".

Se a impressora já estava pareada e deu problema, remova o pareamento antigo, reinicie o Bluetooth e repita os passos 2 e 3:
  bluetoothctl remove AA:BB:CC:DD:EE:FF
  sudo systemctl restart bluetooth

4. Imprima pelo Printcore Thermic:
  - Abra o app e carregue a etiqueta (ZPL, PDF, NF-e etc.).
  - Clique em Pré-visualizar.
  - Clique em Configurar BT, escolha a impressora e clique em Parear.
  - Ajuste Canal RFCOMM (padrão 1), Gap, Densidade, Cópias e Imagem comprimida (ZBITMAP).
  - Clique em Imprimir.
Depois da primeira configuração, Imprimir BT envia direto para a última impressora usada.

5. Se algo não funcionar:
  - Não encontrou: confira se a impressora está ligada e refaça o scan on.
  - Não pareou: pareie pelas configurações do sistema ou remova o pareamento antigo e reinicie o serviço bluetooth.
  - Não imprimiu: desmarque Imagem comprimida (ZBITMAP) ou troque o Canal RFCOMM (1, 2, 3...).
  - Canal diferente: se disponível, use sdptool browse AA:BB:CC:DD:EE:FF e informe o canal em Configurar BT.
  - Conexão recusada: desconecte celulares/outros aparelhos; a impressora aceita só uma conexão por vez.
  - Alternativa por cabo: use Imprimir USB (CUPS).

Assinatura e verificação

Os pacotes .deb são assinados com a chave GPG do mantenedor (Flavio Tiago Solai). A chave pública está em printcore-thermic-signing-key.asc e também é anexada em cada release.

  debsigs --verify printcore-thermic_1.5_all.deb
  gpg --verify printcore-thermic_1.5_all.deb.asc printcore-thermic_1.5_all.deb
  sha256sum -c SHA256SUMS
  gpg --verify SHA256SUMS.asc SHA256SUMS

Licença

MIT. Veja LICENSE; os componentes de terceiros estão em LICENSES.txt.
