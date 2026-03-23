import os
import zipfile
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pathlib import Path
from collections import defaultdict
import threading


class OrganizadorApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Organizador de arquivos E-Carta")
        self.root.geometry("650x580")
        self.root.configure(bg="#f0f0f0")

        style = ttk.Style()
        style.configure("TButton", font=("Segoe UI", 10))
        style.configure("Header.TLabel", font=("Segoe UI", 12, "bold"), background="#f0f0f0")

        self.setup_ui()

    def setup_ui(self):
        main_frame = ttk.Frame(self.root, padding="20")
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- ORIGEM ---
        ttk.Label(main_frame, text="1. Pasta de Origem .zip", style="Header.TLabel").pack(anchor="w")
        f_origem = ttk.Frame(main_frame)
        f_origem.pack(fill="x", pady=(5, 15))
        self.ent_origem = ttk.Entry(f_origem)
        self.ent_origem.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        ttk.Button(f_origem, text="Buscar", command=lambda: self.select_dir(self.ent_origem)).pack(side=tk.RIGHT)

        # --- DESTINO TXT ---
        ttk.Label(main_frame, text="2. Destino dos Arquivos .txt", style="Header.TLabel").pack(anchor="w")
        f_txt = ttk.Frame(main_frame)
        f_txt.pack(fill="x", pady=(5, 15))
        self.ent_txt = ttk.Entry(f_txt)
        self.ent_txt.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        ttk.Button(f_txt, text="Buscar", command=lambda: self.select_dir(self.ent_txt)).pack(side=tk.RIGHT)

        # --- DESTINO PDF ---
        ttk.Label(main_frame, text="3. Destino dos Arquivos .pdf", style="Header.TLabel").pack(anchor="w")
        self.lbl_pdf_info = ttk.Label(main_frame, text="(Será solicitado após os TXTs)", foreground="gray")
        self.lbl_pdf_info.pack(anchor="w")
        f_pdf = ttk.Frame(main_frame)
        f_pdf.pack(fill="x", pady=(5, 15))
        self.ent_pdf = ttk.Entry(f_pdf, state="disabled")
        self.ent_pdf.pack(side=tk.LEFT, fill="x", expand=True, padx=(0, 5))
        self.btn_pdf = ttk.Button(f_pdf, text="Buscar", state="disabled", command=lambda: self.select_dir(self.ent_pdf))
        self.btn_pdf.pack(side=tk.RIGHT)

        # --- CONSOLE ---
        ttk.Label(main_frame, text="Progresso do Processamento:", style="Header.TLabel").pack(anchor="w")
        self.log_area = tk.Text(main_frame, height=10, font=("Consolas", 9), bg="#ffffff", state="disabled")
        self.log_area.pack(fill="both", expand=True, pady=5)

        # --- BOTÃO INICIAR ---
        self.btn_start = tk.Button(
            main_frame, text="Iniciar organização", bg="#0078d7", fg="white",
            font=("Segoe UI", 11, "bold"), relief="flat", command=self.start_thread
        )
        self.btn_start.pack(fill="x", pady=10)

    def select_dir(self, entry_widget):
        path = filedialog.askdirectory()
        if path:
            entry_widget.config(state="normal")
            entry_widget.delete(0, tk.END)
            entry_widget.insert(0, path)

    def log(self, message):
        self.log_area.config(state="normal")
        self.log_area.insert(tk.END, message + "\n")
        self.log_area.see(tk.END)
        self.log_area.config(state="disabled")
        self.root.update_idletasks()

    def get_unique_path(self, path):
        if not path.exists():
            return path
        counter = 1
        while True:
            new_path = path.parent / f"{path.stem}_copia_{counter}{path.suffix}"
            if not new_path.exists():
                return new_path
            counter += 1

    def extrair(self, origem, destino, ext):
        dest_path = Path(destino)
        p_rastreio = dest_path / "Rastreamento Antecipado"
        p_ar = dest_path / "Devolução AR"
        p_rastreio.mkdir(parents=True, exist_ok=True)
        p_ar.mkdir(parents=True, exist_ok=True)

        count = 0
        for zip_file in Path(origem).rglob('*.zip'):
            with zipfile.ZipFile(zip_file, 'r') as z:
                for member in z.namelist():
                    fname = os.path.basename(member)
                    if not fname or not fname.lower().endswith(ext):
                        continue

                    target_dir = (
                        p_rastreio if any(x in fname.lower() for x in ["rastreamento", "antecipado"])
                        else p_ar if any(x in fname.lower() for x in ["devolucao", "ar"])
                        else dest_path
                    )

                    final_path = self.get_unique_path(target_dir / fname)
                    with z.open(member) as src, open(final_path, "wb") as f:
                        f.write(src.read())

                    count += 1
                    self.log(f"[Extraído] {fname}")
        return count

    # ------------------------------------------------------------------
    # CONSOLIDAÇÃO: Rastreamento Antecipado → agrupa por nº de lote
    # ------------------------------------------------------------------
    def consolidar_rastreamento(self, destino_txt):
        pasta = Path(destino_txt) / "Rastreamento Antecipado"
        txts = list(pasta.glob("*.txt"))

        if not txts:
            self.log("  Nenhum .txt encontrado em Rastreamento Antecipado.")
            return

        # lote_linhas: { "123456": ["linha1", "linha2", ...], ... }
        lote_linhas = defaultdict(list)

        for txt_file in txts:
            try:
                with open(txt_file, "r", encoding="utf-8", errors="replace") as f:
                    for linha in f:
                        linha = linha.rstrip("\n")
                        if not linha.strip():
                            continue
                        # Primeira coluna (separador pipe) = número do lote
                        lote = linha.split("|")[0].strip()
                        if lote:
                            lote_linhas[lote].append(linha)
            except Exception as e:
                self.log(f"  [AVISO] Erro ao ler {txt_file.name}: {e}")

        if not lote_linhas:
            self.log("  Nenhuma linha válida encontrada para consolidar.")
            return

        for lote, linhas in lote_linhas.items():
            nome_saida = f"e-Carta_50402_{lote}.txt"
            caminho_saida = self.get_unique_path(pasta / nome_saida)
            with open(caminho_saida, "w", encoding="utf-8") as f:
                f.write("\n".join(linhas) + "\n")
            self.log(f"  [Consolidado] {nome_saida} → {len(linhas)} linhas")

    # ------------------------------------------------------------------
    # CONSOLIDAÇÃO: Devolução AR → tudo em um único arquivo
    # ------------------------------------------------------------------
    def consolidar_devolucao_ar(self, destino_txt):
        pasta = Path(destino_txt) / "Devolução AR"
        txts = list(pasta.glob("*.txt"))

        if not txts:
            self.log("  Nenhum .txt encontrado em Devolução AR.")
            return

        todas_linhas = []
        for txt_file in txts:
            try:
                with open(txt_file, "r", encoding="utf-8", errors="replace") as f:
                    for linha in f:
                        linha = linha.rstrip("\n")
                        if linha.strip():
                            todas_linhas.append(linha)
            except Exception as e:
                self.log(f"  [AVISO] Erro ao ler {txt_file.name}: {e}")

        if not todas_linhas:
            self.log("  Nenhuma linha válida encontrada para consolidar.")
            return

        nome_saida = "e-Carta_50402_DevolucaoAR.txt"
        caminho_saida = self.get_unique_path(pasta / nome_saida)
        with open(caminho_saida, "w", encoding="utf-8") as f:
            f.write("\n".join(todas_linhas) + "\n")
        self.log(f"  [Consolidado] {nome_saida} → {len(todas_linhas)} linhas")

    # ------------------------------------------------------------------

    def start_thread(self):
        threading.Thread(target=self.processar, daemon=True).start()

    def processar(self):
        origem = self.ent_origem.get()
        destino_txt = self.ent_txt.get()

        if not origem or not destino_txt:
            messagebox.showwarning("Atenção", "Preencha a origem e o destino dos TXTs!")
            return

        self.btn_start.config(state="disabled", text="Processando...", bg="#cccccc")

        try:
            # ETAPA 1: Extrair TXTs
            self.log(">>> Iniciando extração .txt...")
            total_txt = self.extrair(origem, destino_txt, ".txt")
            self.log(f"--- Fim da Etapa 1: {total_txt} arquivos extraídos.")

            # ETAPA 2: Consolidar Rastreamento Antecipado (por lote)
            self.log("\n>>> Consolidando TXTs de Rastreamento Antecipado por lote...")
            self.consolidar_rastreamento(destino_txt)

            # ETAPA 3: Consolidar Devolução AR (único arquivo)
            self.log("\n>>> Consolidando TXTs de Devolução AR...")
            self.consolidar_devolucao_ar(destino_txt)

            # ETAPA 4: Habilitar e pedir destino PDF
            self.log("\n>>> Aguardando seleção de pasta para .pdf...")
            self.ent_pdf.config(state="normal")
            self.btn_pdf.config(state="normal")
            self.lbl_pdf_info.config(text="Selecione o novo destino", foreground="red")

            destino_pdf = filedialog.askdirectory(title="Selecione a pasta para os PDFs")

            if destino_pdf:
                self.ent_pdf.delete(0, tk.END)
                self.ent_pdf.insert(0, destino_pdf)
                self.log(f">>> Iniciando extração de PDFs em: {destino_pdf}")
                total_pdf = self.extrair(origem, destino_pdf, ".pdf")
                self.log(f"--- Fim da Etapa 4: {total_pdf} arquivos PDF extraídos.")
                messagebox.showinfo("Sucesso", "Processo concluído com sucesso!")
            else:
                self.log("!!! Extração de PDF cancelada pelo usuário.")
                messagebox.showinfo("Concluído", "TXTs processados e consolidados com sucesso!\n(PDFs ignorados)")

        except Exception as e:
            self.log(f"ERRO: {str(e)}")
            messagebox.showerror("Erro Crítico", str(e))

        finally:
            self.btn_start.config(state="normal", text="Iniciar organização", bg="#0078d7")


if __name__ == "__main__":
    root = tk.Tk()
    app = OrganizadorApp(root)
    root.mainloop()
