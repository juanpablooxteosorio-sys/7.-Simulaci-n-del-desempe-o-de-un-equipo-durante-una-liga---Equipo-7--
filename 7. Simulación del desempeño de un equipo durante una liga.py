import simpy #Controla el avance de las jornadas semana a semana
import random #Genera la cantidad de goles basándose en una distribución normal
import csv #Modulo para leer y escribir archivos en formato CSV
import os # Checa si el archivo .csv esta en el sistema, sino la crea
import tkinter as tk #Interfaz grafica 
from tkinter import ttk, filedialog, messagebox #Cosas de la intefaz grafica

# 1. LOGICA DEL SIMULADOR (MODELO)

class Equipo:
    def __init__(self, id_eq, nombre, fuerza, prom_goles):
        self.id = id_eq
        self.nombre = nombre
        self.fuerza = int(fuerza)
        self.prom_goles = float(prom_goles)
        
        # Stats de Temporada
        self.reset()

    def reset(self):
        self.puntos = 0
        self.goles_favor = 0
        self.goles_contra = 0
        self.ganados = 0
        self.empatados = 0
        self.perdidos = 0
        self.partidos_jugados = 0
        self.historial_jornadas = [] # Lista de diccionarios

    @property #convierte un método de una clase en un atributo
    def diferencia_goles(self):
        return self.goles_favor - self.goles_contra

class LigaManager:
    def __init__(self, env, equipos):
        self.env = env
        self.equipos = equipos
        self.calendario = self.generar_calendario_round_robin()

    def generar_calendario_round_robin(self):
        equipos_temp = list(self.equipos)
        if len(equipos_temp) % 2 != 0:
            equipos_temp.append(None)
        
        n = len(equipos_temp)
        jornadas = []
        for ronda in range(n - 1):
            partidos_ronda = []
            for i in range(n // 2):
                local = equipos_temp[i]
                visita = equipos_temp[n - 1 - i]
                if local and visita:
                    partidos_ronda.append((local, visita))
            jornadas.append(partidos_ronda)
            equipos_temp.insert(1, equipos_temp.pop())
        return jornadas

    def jugar_partido(self, local, visita):
        # Lógica Probabilística basada en Fuerza (Poisson)
        diff = (local.fuerza - visita.fuerza) / 100.0
        
        exp_gl = max(0.1, local.prom_goles * (1 + diff))
        exp_gv = max(0.1, visita.prom_goles * (1 - diff))
        
        # Factor aleatorio (Distribución Normal para variar Poisson)
        gl = int(max(0, random.gauss(exp_gl, 0.6))) #goles local
        gv = int(max(0, random.gauss(exp_gv, 0.6))) #goles visitante
        
        # Actualizar Stats
        local.goles_favor += gl
        local.goles_contra += gv
        visita.goles_favor += gv
        visita.goles_contra += gl
        local.partidos_jugados += 1
        visita.partidos_jugados += 1
        
        res_local, res_visita = "", ""
        
        if gl > gv: #Condiciones goles locales - Goles visitante
            local.puntos += 3
            local.ganados += 1
            visita.perdidos += 1
            res_local, res_visita = "Victoria", "Derrota"
        elif gv > gl:
            visita.puntos += 3
            visita.ganados += 1
            local.perdidos += 1
            res_local, res_visita = "Derrota", "Victoria"
        else:
            local.puntos += 1
            visita.puntos += 1
            local.empatados += 1
            visita.empatados += 1
            res_local, res_visita = "Empate", "Empate"

        return res_local, res_visita, gl, gv

    def proceso_temporada(self):
        for num_jornada, partidos in enumerate(self.calendario, 1):
            # Jugar jornada
            resultados = []
            for local, visita in partidos:
                rl, rv, gl, gv = self.jugar_partido(local, visita)
                resultados.append({'local': local, 'visita': visita, 'rl': rl, 'rv': rv, 'gl': gl, 'gv': gv})
            
            # Calcular tabla tras jornada
            tabla = sorted(self.equipos, key=lambda x: (x.puntos, x.diferencia_goles), reverse=True)
            
            # Guardar historial
            for r in resultados:
                pos_l = tabla.index(r['local']) + 1
                r['local'].historial_jornadas.append({
                    'jornada': num_jornada, 'rival': r['visita'].nombre,
                    'resultado': r['rl'], 'marcador': f"{r['gl']}-{r['gv']}", 'posicion': pos_l
                })
                
                pos_v = tabla.index(r['visita']) + 1
                r['visita'].historial_jornadas.append({
                    'jornada': num_jornada, 'rival': r['local'].nombre,
                    'resultado': r['rv'], 'marcador': f"{r['gv']}-{r['gl']}", 'posicion': pos_v
                })
            
            yield self.env.timeout(1)

# INTERFAZ GRÁFICA (VISTA)

class AppFutbolMX:
    def __init__(self, root):
        self.root = root
        self.root.title("Simulador LIGA MX - Monte Carlo y SimPy")
        self.root.geometry("1100x700")
        
        # Estilos visuales
        self.estilar_interfaz()
        
        self.equipos = []
        self.archivo_csv = "equipos_ligamx.csv"
        self.var_equipo = tk.StringVar()
        self.var_simulaciones = tk.IntVar(value=100)
        
        self.crear_layout()
        self.verificar_csv()

    def estilar_interfaz(self):
        """Configura colores y fuentes para que se vea moderno"""
        style = ttk.Style()
        style.theme_use('clam') # Tema 
        
        # Colores
        bg_color = "#f0f2f5"
        header_bg = "#1a237e" # Azul oscuro
        text_color = "#333333"
        accent_color = "#4caf50" # Verde
        
        self.root.configure(bg=bg_color)
        
        # Estilos específicos
        style.configure("TFrame", background=bg_color)
        style.configure("TLabel", background=bg_color, foreground=text_color, font=("Segoe UI", 10))
        style.configure("Header.TLabel", background=header_bg, foreground="white", font=("Segoe UI", 14, "bold"))
        style.configure("Card.TLabel", background="white", font=("Segoe UI", 12, "bold"), relief="solid")
        style.configure("TButton", font=("Segoe UI", 10, "bold"), padding=6)
        
        # Estilo para la Tabla (Treeview)
        style.configure("Treeview", font=("Segoe UI", 9), rowheight=25)
        style.configure("Treeview.Heading", font=("Segoe UI", 10, "bold"), background="#ddd")

    def verificar_csv(self):
        if not os.path.exists(self.archivo_csv):
            # DATOS LIGA MX FUERZA PROB DE GANAR
            header = ["Equipo", "Fuerza", "PromedioGoles"]
            data = [
                ["América", "92", "2.1"],
                ["Tigres", "91", "2.0"],
                ["Toluca", "90", "1.9"],
                ["Rayados", "90", "1.9"],
                ["Cruz Azul", "88", "1.8"],
                ["Chivas", "86", "1.5"],
                ["Pachuca", "85", "1.7"],
                ["Pumas", "84", "1.4"],
                ["León", "83", "1.6"],
                ["Atlas", "80", "1.1"],
                ["Santos", "81", "1.4"],
                ["Puebla", "78", "1.2"],
                ["Tijuana", "77", "1.3"],
                ["Necaxa", "76", "1.1"],
                ["Mazatlán", "74", "1.0"],
                ["Juárez", "75", "1.0"],
                ["San Luis", "79", "1.3"],
                ["Querétaro", "73", "0.9"]
            ]
            try:
                with open(self.archivo_csv, 'w', newline='', encoding='utf-8') as f:
                    writer = csv.writer(f)
                    writer.writerow(header)
                    writer.writerows(data)
            except:
                pass
        self.cargar_datos()

    def cargar_datos(self):
        self.equipos = []
        try:
            with open(self.archivo_csv, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for i, row in enumerate(reader):
                    self.equipos.append(Equipo(i, row['Equipo'], row['Fuerza'], row['PromedioGoles']))
            
            nombres = [e.nombre for e in self.equipos]
            self.combo_equipos['values'] = nombres
            if nombres: self.combo_equipos.current(0)
        except Exception as e:
            messagebox.showerror("Error", f"No se pudo cargar CSV: {e}")

    def crear_layout(self):
        header_frame = tk.Frame(self.root, bg="#1a237e", height=60)
        header_frame.pack(fill="x")
        lbl_titulo = tk.Label(header_frame, text="SIMULADOR DE TEMPORADA - LIGA MX", 
                              bg="#1a237e", fg="white", font=("Segoe UI", 16, "bold"))
        lbl_titulo.pack(pady=15)

        # PANEL DE CONTROL
        control_frame = ttk.LabelFrame(self.root, text="Configuración de Simulación", padding=15)
        control_frame.pack(fill="x", padx=20, pady=10)
        
        ttk.Label(control_frame, text="Equipo a Analizar:").grid(row=0, column=0, padx=10)
        self.combo_equipos = ttk.Combobox(control_frame, textvariable=self.var_equipo, state="readonly", width=25)
        self.combo_equipos.grid(row=0, column=1, padx=10)
        
        ttk.Label(control_frame, text="Nº Simulaciones (Monte Carlo):").grid(row=0, column=2, padx=10)
        ttk.Entry(control_frame, textvariable=self.var_simulaciones, width=10).grid(row=0, column=3, padx=10)
        
        btn_run = ttk.Button(control_frame, text="▶ EJECUTAR ANÁLISIS", command=self.ejecutar)
        btn_run.grid(row=0, column=4, padx=20, sticky="ew")

        # RESULTADOS - DASHBOARD
        self.dash_frame = ttk.LabelFrame(self.root, text="Estadísticas Clave (Promedios tras N simulaciones)", padding=10)
        self.dash_frame.pack(fill="x", padx=20, pady=5)
        
        # Variables para las "Tarjetas" de datos
        self.lbl_campeon = self.crear_tarjeta(self.dash_frame, "Prob. Campeón", "0.0%")
        self.lbl_posicion = self.crear_tarjeta(self.dash_frame, "Posición Esperada", "-")
        self.lbl_puntos = self.crear_tarjeta(self.dash_frame, "Puntos Promedio", "0")
        self.lbl_record = self.crear_tarjeta(self.dash_frame, "Récord (Ult. Torneo)", "0-0-0")

        # DETALLE JORNADA A JORNADA 
        detalle_frame = ttk.LabelFrame(self.root, text="Detalle de la Última Temporada Simulada (Paso a Paso)", padding=10)
        detalle_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # Treeview (Tabla)
        cols = ("Jornada", "Rival", "Marcador", "Resultado", "Puntos", "Pos. Tabla")
        self.tree = ttk.Treeview(detalle_frame, columns=cols, show='headings', selectmode="browse")
        
        # Configurar columnas
        anchos = [60, 150, 80, 100, 60, 100]
        aligns = ["center", "w", "center", "center", "center", "center"]
        
        for col, ancho, ali in zip(cols, anchos, aligns):
            self.tree.heading(col, text=col)
            self.tree.column(col, width=ancho, anchor=ali)
            
        scroll = ttk.Scrollbar(detalle_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

    def crear_tarjeta(self, parent, titulo, valor_inicial):
        """Crea un widget tipo 'Card' para mostrar números grandes"""
        frame = tk.Frame(parent, bg="white", bd=1, relief="solid")
        frame.pack(side="left", fill="x", expand=True, padx=5)
        
        tk.Label(frame, text=titulo, bg="white", fg="#666", font=("Segoe UI", 9)).pack(pady=(5,0))
        lbl_valor = tk.Label(frame, text=valor_inicial, bg="white", fg="#1a237e", font=("Segoe UI", 16, "bold"))
        lbl_valor.pack(pady=(0,5))
        return lbl_valor

    def ejecutar(self):
        nombre_obj = self.var_equipo.get()
        if not nombre_obj: return
        
        equipo_foco = next((e for e in self.equipos if e.nombre == nombre_obj), None)
        n_sims = self.var_simulaciones.get()
        
        # Variables acumuladoras Monte Carlo
        conteo_campeon = 0
        suma_posiciones = 0
        suma_puntos = 0
        
        # Ultima tabla para referencia
        ultima_tabla_global = []

        for i in range(n_sims):
            for eq in self.equipos: eq.reset()
            
            #Simula
            env = simpy.Environment()
            manager = LigaManager(env, self.equipos)
            env.process(manager.proceso_temporada())
            env.run()
            
            # Imprime los resultados
            tabla = sorted(self.equipos, key=lambda x: (x.puntos, x.diferencia_goles), reverse=True)
            rank = tabla.index(equipo_foco) + 1
            
            if rank == 1: conteo_campeon += 1
            suma_posiciones += rank
            suma_puntos += equipo_foco.puntos
            
            if i == n_sims - 1:
                ultima_tabla_global = list(tabla)
        
        # Actualiza Dashboard
        prob_camp = (conteo_campeon / n_sims) * 100
        prom_pos = suma_posiciones / n_sims
        prom_pts = suma_puntos / n_sims
        record_str = f"{equipo_foco.ganados}G - {equipo_foco.empatados}E - {equipo_foco.perdidos}P"
        
        self.lbl_campeon.config(text=f"{prob_camp:.1f}%")
        self.lbl_posicion.config(text=f"{prom_pos:.1f}º")
        self.lbl_puntos.config(text=f"{prom_pts:.0f}")
        self.lbl_record.config(text=record_str)
        
        # Actualizar Tabla de Jornadas 
        # Limpiar tabla
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # Puntos acumulados auxiliar para mostrar en tabla
        pts_acum = 0
        
        # Ordenar historial por jornada
        historial_ordenado = sorted(equipo_foco.historial_jornadas, key=lambda x: x['jornada'])
        
        for h in historial_ordenado:
            res_str = h['resultado']
            # Calcular puntos sumados en ese partido para mostrar
            pts_ganados = 3 if res_str == "Victoria" else 1 if res_str == "Empate" else 0
            pts_acum += pts_ganados
            
            # Colorear filas
            tag = "win" if res_str == "Victoria" else "loss" if res_str == "Derrota" else "draw"
            
            valores = (h['jornada'], h['rival'], h['marcador'], res_str, pts_acum, f"{h['posicion']}º")
            self.tree.insert("", "end", values=valores, tags=(tag,))

        # Configurar colores de filas
        self.tree.tag_configure("win", foreground="green")
        self.tree.tag_configure("loss", foreground="red")
        self.tree.tag_configure("draw", foreground="#f57f17") # Naranja oscuro
        
        messagebox.showinfo("Simulación Completa", f"Se han simulado {n_sims} torneos exitosamente.")

if __name__ == "__main__":
    root = tk.Tk()
    app = AppFutbolMX(root)
    root.mainloop()