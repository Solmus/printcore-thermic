# Printcore Thermic 1.5

Conversor de etiquetas Zebra ZPL em PDF/PNG e impressão em impressoras térmicas, por CUPS (USB) ou Bluetooth. A conversão é feita no próprio computador, sem internet. Antes chamado de **Zpl Print**.

## Novidades da 1.5

- Abre PDF e NF-e (XML, DANFE Simplificado) com pré-visualização ajustada à etiqueta.
- Botão Imprimir BT envia direto para a última impressora.
- Imprimir agora se chama Imprimir USB.
- Tutorial de pareamento Bluetooth disponível na tela principal do app (**Tutorial BT**) e neste README.
- Instalador `.deb` assinado (Debian/Ubuntu/Mint).

## Novidades da 1.4

- Novo nome: Printcore Thermic (antes Zpl Print).
- Impressão por Bluetooth clássico (SPP), com procura e pareamento pelo app.
- Janela de Bluetooth com o tema do app, imagem comprimida e conexão mantida por 60 s.

## Instalação (Linux)

### Pacote `.deb` assinado (recomendado)

Baixe o instalador e os arquivos de verificação na página de releases:

**https://github.com/Solmus/printcore-thermic/releases/latest**

```bash
# Opcional: conferir a assinatura GPG do pacote
gpg --import printcore-thermic-signing-key.asc
gpg --verify printcore-thermic_1.5_all.deb.asc printcore-thermic_1.5_all.deb
sha256sum -c SHA256SUMS

# Instalar (já inclui as dependências GTK3/WebKitGTK, PyGObject, Pillow, BlueZ)
sudo apt install ./printcore-thermic_1.5_all.deb
```

O `.deb` tem assinatura embutida (debsigs, tipo `origin`) e assinatura destacada `.deb.asc`.
Abra pelo menu do sistema ou execute `printcore-thermic`.
Para remover: `sudo apt remove printcore-thermic` (ou `sudo apt purge printcore-thermic`).

### A partir do código-fonte

```bash
git clone https://github.com/Solmus/printcore-thermic.git printcore-thermic
cd printcore-thermic
sudo ./install.sh --with-deps
```

Sem `sudo`, o app é instalado em `~/.local`; nesse caso, instale antes as dependências: GTK3, WebKitGTK 4.x, PyGObject, pycairo, Pillow e BlueZ.

Para remover: `sudo ./desinstalar.sh` (ou sem `sudo`, se instalou assim).

### Gerar o `.deb` localmente

Requer `dpkg-deb`, `gpg` e uma chave secreta no chaveiro (`ar` para o fallback de assinatura):

```bash
./packaging/build-deb.sh                 # gera dist/printcore-thermic_1.5_all.deb assinado
GPG_KEY=SEU_KEYID ./packaging/build-deb.sh
./packaging/build-deb.sh --no-sign       # apenas para testes
```

Quem tinha o Zpl Print deve desinstalá-lo com o `desinstalar.sh` da versão antiga. As preferências não são migradas.

## Uso

1. Cole o código ZPL ou importe `.txt`, `.zip`, `.pdf` ou `.xml` (NF-e).
2. Ajuste densidade, largura, altura e rotação.
3. Clique em **Imprimir USB** (CUPS) ou **Imprimir BT**.

## Pareamento Bluetooth

A impressora precisa aceitar **TSPL** e Bluetooth clássico (SPP). Faça o pareamento uma vez; depois o app envia as etiquetas direto para ela. O mesmo tutorial está disponível no app pelo botão **Tutorial BT** e no arquivo [`Orientações de pareamento Bluetooth.txt`](Orientações%20de%20pareamento%20Bluetooth.txt).

### 1. Prepare o sistema

```bash
sudo apt install bluez python3-pil
sudo systemctl enable --now bluetooth
```

No pacote `.deb`, as dependências já são instaladas automaticamente.

### 2. Descubra o endereço MAC da impressora

Ligue a impressora e abra o `bluetoothctl`:

```bash
bluetoothctl
```

Dentro dele, digite uma linha por vez:

```text
power on
agent KeyboardDisplay
default-agent
scan on
```

Aguarde aparecer a impressora, por exemplo:

```text
Device AA:BB:CC:DD:EE:FF BlueTooth Printer
```

Anote o endereço MAC (no exemplo, `AA:BB:CC:DD:EE:FF`) e troque-o pelo endereço real da sua impressora nos comandos abaixo.

### 3. Pareie e confie na impressora

Ainda no `bluetoothctl`:

```text
pair AA:BB:CC:DD:EE:FF
trust AA:BB:CC:DD:EE:FF
scan off
quit
```

Se pedir PIN, tente `0000` ou `1234`. Aguarde a mensagem `Pairing successful`.

Se a impressora já estava pareada e deu problema, remova o pareamento antigo, reinicie o Bluetooth e repita os passos 2 e 3:

```bash
bluetoothctl remove AA:BB:CC:DD:EE:FF
sudo systemctl restart bluetooth
```

### 4. Imprima pelo Printcore Thermic

1. Abra o Printcore Thermic e carregue a etiqueta (ZPL, PDF, NF-e etc.).
2. Clique em **Pré-visualizar** para conferir a etiqueta.
3. Clique em **Configurar BT**.
4. Escolha a impressora na lista e clique em **Parear**.
5. Ajuste, se necessário:
   - **Canal RFCOMM** (padrão 1)
   - **Gap (mm)**, **Densidade** e **Cópias**
   - **Imagem comprimida (ZBITMAP)** — desmarque se a impressão não sair
6. Clique em **Imprimir**.

Depois da primeira configuração, o botão **Imprimir BT** envia direto para a última impressora usada, sem abrir a janela de configuração.

### 5. Se algo não funcionar

- **Não encontrou a impressora:** verifique se ela está ligada, se o Bluetooth do PC está ativo e refaça o `scan on`. Desligue e ligue a impressora se necessário.
- **Não pareou:** pareie pelas configurações de Bluetooth do sistema ou remova o pareamento antigo, reinicie o serviço `bluetooth` e tente novamente. Se pedir PIN, tente `0000` ou `1234`.
- **Não imprimiu:** desmarque **Imagem comprimida (ZBITMAP)** na janela **Configurar BT** ou troque o **Canal RFCOMM** (teste 1, 2, 3...).
- **Canal RFCOMM diferente:** se o comando existir no seu sistema, veja o canal com `sdptool browse AA:BB:CC:DD:EE:FF` e informe o canal encontrado em **Configurar BT**.
- **Conexão recusada ou queda constante:** desconecte celulares e outros aparelhos da impressora — ela normalmente aceita apenas uma conexão por vez. Desligar e ligar a impressora também ajuda a liberar a conexão.
- **Alternativa por cabo:** use **Imprimir USB**, que envia pela fila do CUPS.

## Assinatura e verificação

Os pacotes `.deb` são assinados com a chave GPG do mantenedor (`Flavio Tiago Solai`). A chave pública está em [`printcore-thermic-signing-key.asc`](printcore-thermic-signing-key.asc) e também é anexada em cada release.

- Assinatura embutida no `.deb`: `debsigs --verify printcore-thermic_1.5_all.deb`
- Assinatura destacada: `gpg --verify printcore-thermic_1.5_all.deb.asc printcore-thermic_1.5_all.deb`
- Checksums: `sha256sum -c SHA256SUMS` e `gpg --verify SHA256SUMS.asc SHA256SUMS`

## Licença

MIT. Veja `LICENSE`; os componentes de terceiros estão em `LICENSES.txt`.
