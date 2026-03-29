import os
import shutil
from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QPushButton,
    QTreeWidget, QTreeWidgetItem, QLabel, QComboBox, QMessageBox, QTabWidget, QHeaderView, QProgressBar, QSystemTrayIcon, QStyle, QApplication
)
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtGui import QFont, QIcon, QColor
from .config import load_config, load_rules
from .providers import LocalDriveProvider, detect_cloud_folders
from .scanner import find_duplicates, compare_sources
from .actions import keep, move, delete, copy, sync_copy, sync_move

class ScanThread(QThread):
    progress = Signal(int)
    done = Signal(str, list)

    def __init__(self, source_name, folders):
        super().__init__()
        self.source_name = source_name
        self.provider = LocalDriveProvider(source_name, folders)

    def run(self):
        def cb(p):
            self.progress.emit(p)
        items = self.provider.scan(cb)
        self.done.emit(self.source_name, items)

class SyncThread(QThread):
    progress = Signal(int)
    done = Signal(str)

    def __init__(self, action, items, target_base, overwrite):
        super().__init__()
        self.action = action
        self.items = items
        self.target_base = target_base
        self.overwrite = overwrite

    def run(self):
        def cb(p):
            self.progress.emit(p)
        if self.action == "copy":
            sync_copy(self.items, self.target_base, self.overwrite, cb)
        else:
            sync_move(self.items, self.target_base, self.overwrite, cb)
        self.done.emit(self.action)

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Organizador MultiDrive Pro (Modo Local Inteligente)")
        self.resize(1150, 750)
        self.setStyleSheet("""
            QWidget { background-color: #1e1e2e; color: #cdd6f4; font-family: 'Segoe UI', sans-serif; }
            QPushButton { background-color: #89b4fa; color: #11111b; border: none; border-radius: 6px; padding: 10px 16px; font-weight: bold; }
            QPushButton:hover { background-color: #b4befe; }
            QPushButton:pressed { background-color: #74c7ec; }
            QPushButton:disabled { background-color: #45475a; color: #a6adc8; }
            QPushButton:checked { background-color: #a6e3a1; border: 2px solid #94e2d5; }
            QTreeWidget { background-color: #181825; alternate-background-color: #1e1e2e; border: 1px solid #313244; border-radius: 6px;}
            QHeaderView::section { background-color: #313244; color: #cdd6f4; padding: 6px; border: none; font-weight: bold; text-align: left; }
            QProgressBar { border: 1px solid #313244; border-radius: 4px; text-align: center; color: white; background-color: #181825;}
            QProgressBar::chunk { background-color: #a6e3a1; border-radius: 3px; }
            QTabWidget::pane { border: 1px solid #313244; border-radius: 6px; top: -1px; }
            QTabBar::tab { background: #181825; padding: 10px 24px; border-top-left-radius: 6px; border-top-right-radius: 6px; margin-right: 2px;}
            QTabBar::tab:selected { background: #313244; font-weight: bold; }
            .Card { background: #313244; border-radius: 8px; padding: 16px; margin: 8px; }
            .ActionGreen { background-color: #a6e3a1; color: #11111b; font-size: 15px; }
            .ActionGreen:hover { background-color: #94e2d5; }
        """)

        self.tray = QSystemTrayIcon(self)
        self.tray.setIcon(self.style().standardIcon(QStyle.SP_ComputerIcon))
        self.tray.show()

        self.cloud_paths = detect_cloud_folders()
        self.items = {"local": [], "gdrive": [], "onedrive": []}
        self.threads = []

        self._gui()

    def _gui(self):
        main_layout = QVBoxLayout(self)

        self.tabs = QTabWidget()
        main_layout.addWidget(self.tabs)

        self._build_tab_scanner()
        self._build_tab_correlate()
        self._build_tab_duplicates()
        self._build_tab_sync()

        # Status & Footer
        footer = QHBoxLayout()
        self.status = QLabel("Pronto para escanear.")
        self.status.setFont(QFont("Segoe UI", 10, QFont.Bold))
        self.progress_bar = QProgressBar()
        self.progress_bar.setValue(0)
        self.progress_bar.setTextVisible(True)
        self.progress_bar.setFormat("%p%")
        
        footer.addWidget(self.status, stretch=2)
        footer.addWidget(self.progress_bar, stretch=1)
        main_layout.addLayout(footer)

    def get_storage_str(self, path):
        try:
            total, used, free = shutil.disk_usage(path)
            gb = 1024**3
            percent = (used / total) * 100
            return f"{used/gb:.1f}GB / {total/gb:.1f}GB ({percent:.1f}%)"
        except:
            return "Desconhecido"

    def _build_tab_scanner(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        head_layout = QHBoxLayout()
        head_layout.addWidget(QLabel("Gestor de Armazenamento: Verifique o espaço livre nos seus discos."))
        self.btn_scan_all = QPushButton("🚀 Analisar Todos Juntos")
        self.btn_scan_all.setProperty("class", "ActionGreen")
        self.btn_scan_all.clicked.connect(self.scan_all)
        head_layout.addWidget(self.btn_scan_all)
        layout.addLayout(head_layout)

        cards_layout = QHBoxLayout()
        
        # Local
        card_l = QWidget(); card_l.setProperty("class", "Card"); c_l = QVBoxLayout(card_l)
        c_l.addWidget(QLabel("💻 Computador Local"))
        if not self.cloud_paths['local']: c_l.addWidget(QLabel("Pastas base não identificadas."))
        for p in self.cloud_paths['local']:
            st = self.get_storage_str(p)
            c_l.addWidget(QLabel(f"📂 {p}\n💾 {st}"))
        self.btn_scan_l = QPushButton("Analisar Local")
        self.btn_scan_l.clicked.connect(lambda: self.start_scan('local'))
        c_l.addWidget(self.btn_scan_l)
        cards_layout.addWidget(card_l)

        # GDrive
        card_g = QWidget(); card_g.setProperty("class", "Card"); c_g = QVBoxLayout(card_g)
        c_g.addWidget(QLabel("☁️ Google Drive"))
        if not self.cloud_paths['gdrive']: c_g.addWidget(QLabel("Nenhuma pasta GDrive local detectada."))
        for p in self.cloud_paths['gdrive']:
            st = self.get_storage_str(p)
            c_g.addWidget(QLabel(f"📂 {p}\n💾 {st}"))
        self.btn_scan_g = QPushButton("Analisar Google Drive")
        self.btn_scan_g.setEnabled(bool(self.cloud_paths['gdrive']))
        self.btn_scan_g.clicked.connect(lambda: self.start_scan('gdrive'))
        c_g.addWidget(self.btn_scan_g)
        cards_layout.addWidget(card_g)

        # OneDrive
        card_o = QWidget(); card_o.setProperty("class", "Card"); c_o = QVBoxLayout(card_o)
        c_o.addWidget(QLabel("☁️ OneDrive"))
        if not self.cloud_paths['onedrive']: c_o.addWidget(QLabel("Nenhuma pasta OneDrive detectada."))
        for p in self.cloud_paths['onedrive']:
            st = self.get_storage_str(p)
            c_o.addWidget(QLabel(f"📂 {p}\n💾 {st}"))
        self.btn_scan_o = QPushButton("Analisar OneDrive")
        self.btn_scan_o.setEnabled(bool(self.cloud_paths['onedrive']))
        self.btn_scan_o.clicked.connect(lambda: self.start_scan('onedrive'))
        c_o.addWidget(self.btn_scan_o)
        cards_layout.addWidget(card_o)

        layout.addLayout(cards_layout)
        layout.addStretch()
        self.tabs.addTab(tab, "1. 🏠 HDDs e Drives")

    def _build_tab_correlate(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        top = QHBoxLayout()
        self.btn_refresh_corr = QPushButton("🔄 Atualizar")
        self.btn_refresh_corr.clicked.connect(self.refresh_correlate)
        
        self.btn_sel_both = QPushButton("☑️ Iguais")
        self.btn_sel_both.setCheckable(True)
        self.btn_sel_both.clicked.connect(self.on_sel_both)
        
        self.btn_sel_diff = QPushButton("☑️ Diferenças")
        self.btn_sel_diff.setCheckable(True)
        self.btn_sel_diff.clicked.connect(self.on_sel_diff)

        self.btn_sel_gdrive = QPushButton("☑️ Só GDrive")
        self.btn_sel_gdrive.setCheckable(True)
        self.btn_sel_gdrive.clicked.connect(lambda: self.on_sel_exclusive("gdrive"))

        self.btn_sel_onedrive = QPushButton("☑️ Só OneDrive")
        self.btn_sel_onedrive.setCheckable(True)
        self.btn_sel_onedrive.clicked.connect(lambda: self.on_sel_exclusive("onedrive"))

        self.btn_sel_local = QPushButton("☑️ Só Local")
        self.btn_sel_local.setCheckable(True)
        self.btn_sel_local.clicked.connect(lambda: self.on_sel_exclusive("local"))

        top.addWidget(QLabel("Selecionar:"))
        top.addWidget(self.btn_sel_both)
        top.addWidget(self.btn_sel_diff)
        top.addWidget(self.btn_sel_gdrive)
        top.addWidget(self.btn_sel_onedrive)
        top.addWidget(self.btn_sel_local)
        top.addStretch()
        top.addWidget(self.btn_refresh_corr)
        layout.addLayout(top)

        self.tree_corr = QTreeWidget()
        self.tree_corr.setHeaderLabels([" ", "Caminho Relativo (Base)", "Tamanho", "💻 Local", "☁️ GDrive", "☁️ OneDrive"])
        self.tree_corr.header().setSectionResizeMode(1, QHeaderView.Stretch)
        self.tree_corr.setAlternatingRowColors(True)
        self.tree_corr.setSelectionMode(QTreeWidget.ExtendedSelection)
        layout.addWidget(self.tree_corr)
        
        # Ações na Correlação
        act_layout = QHBoxLayout()
        self.combo_corr_action = QComboBox()
        self.combo_corr_action.addItems(["Copiar Marcados", "Mover Marcados", "Apagar Marcados"])
        self.btn_apply_corr = QPushButton("🚀 Aplicar em Selecionados")
        self.btn_apply_corr.clicked.connect(lambda: self.apply_tree_action(self.tree_corr, self.combo_corr_action.currentText()))
        act_layout.addWidget(QLabel("Ação (nos arquivos marcados):"))
        act_layout.addWidget(self.combo_corr_action)
        act_layout.addWidget(self.btn_apply_corr)
        layout.addLayout(act_layout)

        self.tabs.addTab(tab, "2. 📊 Visão Consolidada")

    def _uncheck_all_filters(self, keep=None):
        for btn in [self.btn_sel_both, self.btn_sel_diff, self.btn_sel_gdrive, self.btn_sel_onedrive, self.btn_sel_local]:
            if btn != keep: btn.setChecked(False)

    def on_sel_both(self):
        self._uncheck_all_filters(self.btn_sel_both)
        self.select_correlate(lambda l, g, o: (g == "✅" and o == "✅") or (l == "✅" and g == "✅") or (l == "✅" and o == "✅"), highlight_green=True)

    def on_sel_diff(self):
        self._uncheck_all_filters(self.btn_sel_diff)
        self.select_correlate(lambda l, g, o: (g == "✅" and o != "✅") or (o == "✅" and g != "✅") or (l == "✅" and o != "✅") or (o == "✅" and l != "✅"), highlight_green=False)
        
    def on_sel_exclusive(self, src):
        if src == "gdrive":
            self._uncheck_all_filters(self.btn_sel_gdrive)
            self.select_correlate(lambda l, g, o: g == "✅" and l != "✅" and o != "✅", highlight_green=True)
        elif src == "onedrive":
            self._uncheck_all_filters(self.btn_sel_onedrive)
            self.select_correlate(lambda l, g, o: o == "✅" and l != "✅" and g != "✅", highlight_green=True)
        elif src == "local":
            self._uncheck_all_filters(self.btn_sel_local)
            self.select_correlate(lambda l, g, o: l == "✅" and g != "✅" and o != "✅", highlight_green=True)

    def _build_tab_duplicates(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        top = QHBoxLayout()
        self.btn_find_dups = QPushButton("🔍 Procurar Duplicados Internos (Hash MD5)")
        self.btn_find_dups.clicked.connect(self.find_dups)
        top.addWidget(self.btn_find_dups)
        layout.addLayout(top)

        self.tree_dups = QTreeWidget()
        self.tree_dups.setHeaderLabels(["Hash / Arquivos Agrupados", "Fonte", "Caminho Completo"])
        self.tree_dups.header().setSectionResizeMode(2, QHeaderView.Stretch)
        self.tree_dups.setAlternatingRowColors(True)
        self.tree_dups.setSelectionMode(QTreeWidget.ExtendedSelection)
        self.tree_dups.itemChanged.connect(self.on_dup_item_changed)
        layout.addWidget(self.tree_dups)

        # Ações
        act_layout = QHBoxLayout()
        self.combo_dups_action = QComboBox()
        self.combo_dups_action.addItems(["Copiar Marcados", "Mover Marcados", "Apagar Marcados"])
        self.btn_apply_dups = QPushButton("🚀 Aplicar em Marcados")
        self.btn_apply_dups.clicked.connect(lambda: self.apply_tree_action(self.tree_dups, self.combo_dups_action.currentText()))
        act_layout.addWidget(QLabel("Ação:"))
        act_layout.addWidget(self.combo_dups_action)
        act_layout.addWidget(self.btn_apply_dups)
        layout.addLayout(act_layout)

        self.tabs.addTab(tab, "3. 🗑️ Faxina de Duplicados")

    def _build_tab_sync(self):
        tab = QWidget()
        layout = QVBoxLayout(tab)
        
        head = QHBoxLayout()
        head.addWidget(QLabel("Escolha a Origem e a Nuvem/Pasta de Destino para Sincronização Estrutural:"))
        
        self.combo_sync_src = QComboBox()
        self.combo_sync_src.addItems(["local", "gdrive", "onedrive"])
        
        self.combo_sync_dst = QComboBox()
        self.combo_sync_dst.addItems(["gdrive", "onedrive", "local"])
        self.combo_sync_dst.setCurrentIndex(1)
        
        self.btn_eval_sync = QPushButton("🔍 Avaliar Pendências")
        self.btn_eval_sync.clicked.connect(self.eval_sync)
        
        head.addWidget(QLabel("De:"))
        head.addWidget(self.combo_sync_src)
        head.addWidget(QLabel("Para:"))
        head.addWidget(self.combo_sync_dst)
        head.addWidget(self.btn_eval_sync)
        
        layout.addLayout(head)
        
        self.tree_sync = QTreeWidget()
        self.tree_sync.setHeaderLabels(["Caminho (Subpastas serão mantidas)", "Origem", "Tamanho"])
        layout.addWidget(self.tree_sync)
        
        foot = QHBoxLayout()
        self.btn_exec_sync_copy = QPushButton("🚀 Cópia Estrutural (Manter nos dois)")
        self.btn_exec_sync_copy.setProperty("class", "ActionGreen")
        self.btn_exec_sync_copy.clicked.connect(lambda: self.run_sync("copy"))
        
        self.btn_exec_sync_move = QPushButton("📦 Mover Estrutural (Tirar da origem)")
        self.btn_exec_sync_move.clicked.connect(lambda: self.run_sync("move"))
        
        foot.addWidget(self.btn_exec_sync_copy)
        foot.addWidget(self.btn_exec_sync_move)
        layout.addLayout(foot)

        self.tabs.addTab(tab, "4. 🔄 Sincronização Dirigida")

    def eval_sync(self):
        src = self.combo_sync_src.currentText()
        dst = self.combo_sync_dst.currentText()
        if src == dst:
            QMessageBox.warning(self, "Aviso", "A origem e o destino são os mesmos.")
            return
            
        src_items = self.items.get(src, [])
        dst_items = self.items.get(dst, [])
        
        # Encontra o que tá na Origem mas não tá no Destino
        dst_keys = {(i.relpath, i.size) for i in dst_items}
        
        missing = [i for i in src_items if (i.relpath, i.size) not in dst_keys]
        
        self.tree_sync.clear()
        for i in missing:
            item = QTreeWidgetItem(self.tree_sync)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Checked)
            item.setText(0, i.relpath)
            item.setText(1, i.source)
            item.setText(2, str(i.size))
            item.setData(0, Qt.UserRole, i)
            
        total_size = sum(i.size for i in missing) / (1024**2)
        synced = len(src_items) - len(missing)
        self.status.setText(f"{len(missing)} arquivos pendentes para ida de {src} para {dst} (Aproximadamente {total_size:.2f} MB). Já Sincronizados: {synced}.")

    def run_sync(self, action):
        to_process = []
        for i in range(self.tree_sync.topLevelItemCount()):
            item = self.tree_sync.topLevelItem(i)
            if item.checkState(0) == Qt.Checked:
                to_process.append(item.data(0, Qt.UserRole))
                
        if not to_process:
            QMessageBox.warning(self, "Aviso", "Nenhum item marcado para sincronizar.")
            return
            
        dst_src = self.combo_sync_dst.currentText()
        dst_paths = self.cloud_paths.get(dst_src, [])
        if not dst_paths:
            QMessageBox.warning(self, "Erro", f"Sem diretorio base detectado para {dst_src}.")
            return
            
        target_base = dst_paths[0] # Usa o primeiro path base detectado do destino
        
        reply = QMessageBox.question(self, "Sincronização", f"Aplicar {action} em {len(to_process)} itens para '{target_base}'?", QMessageBox.Yes | QMessageBox.No)
        if reply != QMessageBox.Yes: return
        
        reply_ow = QMessageBox.question(self, "Conflitos Históricos", "Se arquivos com o mesmo nome e tamanho idêntico ou diferente já existirem:\nDeseja FORÇAR A SUBSTITUIÇÃO (Sobrescrever)?\n\n'Sim' = Substituir\n'Não' = Ignorar originais mantendo as cópias antigas.", QMessageBox.Yes | QMessageBox.No)
        overwrite = (reply_ow == QMessageBox.Yes)
        
        self.status.setText(f"Iniciando Sincronização em Lote ({action})...")
        self.progress_bar.setValue(0)
        
        # Bloquear botões temporariamente
        self.btn_exec_sync_copy.setEnabled(False)
        self.btn_exec_sync_move.setEnabled(False)
        
        self.sync_thread = SyncThread(action, to_process, target_base, overwrite)
        self.sync_thread.progress.connect(self.progress_bar.setValue)
        self.sync_thread.done.connect(self.on_sync_done)
        self.sync_thread.start()

    def on_sync_done(self, action):
        self.status.setText(f"Sincronização Dirigida ({action}) concluída!")
        self.progress_bar.setValue(100)
        self.btn_exec_sync_copy.setEnabled(True)
        self.btn_exec_sync_move.setEnabled(True)
        self.eval_sync()
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        self.tray.showMessage("Organizador MultiDrive", f"Sincronização {action} finalizada com sucesso!", QSystemTrayIcon.Information, 3000)

    def start_scan(self, source):
        paths = self.cloud_paths.get(source, [])
        if not paths: return
        self.status.setText(f"Iniciando análise de {source.upper()}...")
        self.progress_bar.setValue(0)
        
        import threading
        thread = ScanThread(source, paths)
        thread.progress.connect(self.progress_bar.setValue)
        thread.done.connect(self.on_scan_done)
        self.threads.append((source, thread))
        thread.start()

        self.btn_scan_all.setEnabled(False)

    def scan_all(self):
        for src in ["local", "gdrive", "onedrive"]:
            if self.cloud_paths[src]:
                self.start_scan(src)

    def on_scan_done(self, source, items):
        self.items[source] = items
        self.status.setText(f"Análise de {source.upper()} finalizada! {len(items)} itens encontrados.")
        self.progress_bar.setValue(100)
        import winsound
        winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
        self.tray.showMessage("Organizador MultiDrive", f"Análise de {source.upper()} Concluída!", QSystemTrayIcon.Information, 3000)
        
        # Check if all alive
        if not any(t.isRunning() for s, t in self.threads):
            self.btn_scan_all.setEnabled(True)
            self.refresh_correlate()
            QMessageBox.information(self, "Sucesso", "Todas as análises pendentes foram concluídas!")

    def select_correlate(self, condition, highlight_green=False):
        for i in range(self.tree_corr.topLevelItemCount()):
            item = self.tree_corr.topLevelItem(i)
            l = item.text(3)
            g = item.text(4)
            o = item.text(5)
            if condition(l, g, o):
                item.setCheckState(0, Qt.Checked)
                if highlight_green:
                    item.setBackground(0, QColor("#1e4f3a")) # Darker Green row
                    item.setBackground(1, QColor("#1e4f3a"))
                    item.setBackground(2, QColor("#1e4f3a"))
                    item.setBackground(3, QColor("#1e4f3a"))
                    item.setBackground(4, QColor("#1e4f3a"))
                    item.setBackground(5, QColor("#1e4f3a"))
            else:
                item.setCheckState(0, Qt.Unchecked)
                # Reset background
                item.setBackground(0, QColor(0,0,0,0))
                item.setBackground(1, QColor(0,0,0,0))
                item.setBackground(2, QColor(0,0,0,0))
                item.setBackground(3, QColor(0,0,0,0))
                item.setBackground(4, QColor(0,0,0,0))
                item.setBackground(5, QColor(0,0,0,0))

    def refresh_correlate(self):
        unified = {}
        for src, itms in self.items.items():
            for i in itms:
                key = (i.relpath, i.size)
                if key not in unified:
                    unified[key] = {"local": "❌", "gdrive": "❌", "onedrive": "❌", "files": []}
                unified[key][src] = "✅"
                unified[key]["files"].append(i)
                
        self.tree_corr.clear()
        for (rel, size), data in unified.items():
            item = QTreeWidgetItem(self.tree_corr)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(0, Qt.Unchecked)
            item.setText(1, rel)
            item.setText(2, str(size))
            item.setText(3, data['local']); item.setTextAlignment(3, Qt.AlignCenter)
            item.setText(4, data['gdrive']); item.setTextAlignment(4, Qt.AlignCenter)
            item.setText(5, data['onedrive']); item.setTextAlignment(5, Qt.AlignCenter)
            
            # Store absolute paths in Data for batch actions
            item.setData(0, Qt.UserRole, data["files"])

    def find_dups(self):
        all_items = self.items["local"] + self.items["gdrive"] + self.items["onedrive"]
        dups = find_duplicates(all_items)
        
        self.tree_dups.clear()
        self.tree_dups.blockSignals(True) # Improve performace
        
        for file_hash, file_list in dups.items():
            if not file_list: continue
            
            # Parent item
            parent = QTreeWidgetItem(self.tree_dups)
            parent.setFlags(parent.flags() | Qt.ItemIsUserCheckable)
            parent.setCheckState(0, Qt.Unchecked)
            parent.setText(0, f"Hash: {file_hash[:10]}... ({len(file_list)} duplicatas encontradas)")
            
            # Children items
            for fi in file_list:
                child = QTreeWidgetItem(parent)
                child.setFlags(child.flags() | Qt.ItemIsUserCheckable)
                child.setCheckState(0, Qt.Unchecked)
                import os
                child.setText(0, f"├─ {os.path.basename(fi.path)}")
                child.setText(1, fi.source.upper())
                child.setText(2, fi.path)
                child.setData(0, Qt.UserRole, fi) # Store FileInfo
                
        self.tree_dups.blockSignals(False)
        self.tree_dups.expandAll()
        total_dups = sum(len(l) for l in dups.values())
        self.status.setText(f"Total de {total_dups} arquivos duplicados mapeados.")

    def on_dup_item_changed(self, item, column):
        # Allow checking/unchecking children if parent changes
        if column == 0 and item.parent() is None:
            self.tree_dups.blockSignals(True) # Stop infinite looping via events
            state = item.checkState(0)
            
            if item.childCount() > 0:
                # O primeiro filho (Original) NUNCA é checado automaticamente
                item.child(0).setCheckState(0, Qt.Unchecked) 
                
                # Opcional: Mostrar indicativo visual no primeiro (Original)
                item.child(0).setText(0, str(item.child(0).text(0)).replace("(ORIGINAL)", "").strip() + " (ORIGINAL)")
                item.child(0).setForeground(0, QColor("#a6e3a1"))
                
                # Aplica as opções somente nas cópias subjacentes
                for i in range(1, item.childCount()):
                    item.child(i).setCheckState(0, state)
            
            self.tree_dups.blockSignals(False)

    def get_checked_items(self, tree):
        to_process = []
        for i in range(tree.topLevelItemCount()):
            item = tree.topLevelItem(i)
            # Process tab 2 logic
            if tree == self.tree_corr and item.checkState(0) == Qt.Checked:
                to_process.extend(item.data(0, Qt.UserRole))
                
            # Process tab 3 logic
            if tree == self.tree_dups:
                for j in range(item.childCount()):
                    child = item.child(j)
                    if child.checkState(0) == Qt.Checked:
                        to_process.append(child.data(0, Qt.UserRole))
        return to_process

    def apply_tree_action(self, tree, action_text):
        to_process = self.get_checked_items(tree)
        
        if not to_process:
            QMessageBox.warning(self, "Aviso", "Nenhum item marcado na caixa de seleção.")
            return

        is_delete = "Apagar" in action_text
        is_copy = "Copiar" in action_text
        
        if is_delete:
            reply = QMessageBox.question(self, "Confirmação", f"Apagar definitivamente {len(to_process)} arquivos (inclusive pastas sincronizadas do Drive)?", QMessageBox.Yes | QMessageBox.No)
            if reply == QMessageBox.Yes:
                delete(to_process)
                self.status.setText(f"{len(to_process)} arquivos deletados do PC.")
                
        else:
            from PySide6.QtWidgets import QFileDialog
            folder = QFileDialog.getExistingDirectory(self, "Selecione a pasta de destino")
            if folder:
                if is_copy:
                    copy(to_process, folder)
                    self.status.setText(f"{len(to_process)} arquivos copiados para local seguro.")
                else: # Mover
                    move(to_process, folder)
                    self.status.setText(f"{len(to_process)} arquivos movidos para local seguro.")