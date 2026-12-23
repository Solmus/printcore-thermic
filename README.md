# Printcore Thermic 1.4

Converte etiquetas Zebra ZPL em PDF/PNG e imprime em impressoras térmicas, por CUPS ou Bluetooth. A conversão é feita no próprio computador, sem internet.

## Novidades da 1.4

- Novo nome: Printcore Thermic (antes Zpl Print).
- Impressão por Bluetooth clássico (SPP), com procura e pareamento pelo app.
- Janela de Bluetooth com o tema do app, imagem comprimida e conexão mantida por 60 s.

## Instalação (Linux)

```bash
git clone https://github.com/Solmus/printcore-thermic.git printcore-thermic
cd printcore-thermic
sudo ./install.sh --with-deps
```

Sem `sudo`, o app é instalado em `~/.local`; nesse caso, instale antes as dependências: GTK3, WebKitGTK 4.x, PyGObject, pycairo, Pillow e BlueZ.

Abra pelo menu do sistema ou execute `printcore-thermic`.

Para remover: `sudo ./desinstalar.sh` (ou sem `sudo`, se instalou assim).

Quem tinha o Zpl Print deve desinstalá-lo com o `desinstalar.sh` da versão antiga. As preferências não são migradas.

## Uso

1. Cole ou importe o código ZPL (`.txt` ou `.zip`).
2. Ajuste densidade, largura, altura e rotação.
3. Clique em **Imprimir** (CUPS) ou **Bluetooth**.

## Bluetooth

A impressora precisa aceitar **TSPL** e Bluetooth clássico. Clique em **Procurar**, **Parear** e **Imprimir**.

- Não pareou: pareie pelas configurações do sistema.
- Não imprimiu: desmarque **Imagem comprimida (ZBITMAP)** ou troque o canal RFCOMM.
- Conexão recusada: desconecte outros aparelhos da impressora.

## Licença

MIT. Veja `LICENSE`; os componentes de terceiros estão em `LICENSES.txt`.
