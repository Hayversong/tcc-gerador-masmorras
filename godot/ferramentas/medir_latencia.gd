extends SceneTree
## Mede a latência ponta a ponta da geração pela Godot (sem janela):
## início do processo Python + geração + escrita do JSON (até a Godot perceber
## o fim do processo), leitura e validação do JSON, e preenchimento do
## TileMapLayer.
##   godot --headless --path godot --script res://ferramentas/medir_latencia.gd -- [saida.csv] [repeticoes]
## A espera pelo fim do processo é verificada uma vez por quadro, como na
## ferramenta; sem janela, os quadros não ficam presos à taxa do monitor.

const ALGORITMOS := ["bsp", "digger"]
const TAMANHOS := [Vector2i(40, 30), Vector2i(80, 45), Vector2i(160, 90)]


func _initialize() -> void:
	var args := OS.get_cmdline_user_args()
	var saida := args[0] if args.size() > 0 else ProjectSettings.globalize_path("res://").path_join("../resultados/revisado/latencia_godot.csv").simplify_path()
	var repeticoes := int(args[1]) if args.size() > 1 else 30
	var cena = load("res://cenas/masmorra.tscn").instantiate()
	cena.modo_interativo = false
	root.add_child(cena)
	await process_frame
	DirAccess.make_dir_recursive_absolute(saida.get_base_dir())
	var f := FileAccess.open(saida, FileAccess.WRITE)
	f.store_line("algoritmo,largura,altura,repeticao,semente,processo_ms,leitura_ms,desenho_ms,total_ms")
	# uma geração de aquecimento por algoritmo, descartada
	for alg in ALGORITMOS:
		await cena.gerar(alg, Vector2i(40, 30), 999999)
	for r in repeticoes:
		for tam in TAMANHOS:
			for alg in ALGORITMOS:
				var semente := 8_000_000 + r
				var ok: bool = await cena.gerar(alg, tam, semente)
				if not ok:
					push_error("falhou: %s %s %d: %s" % [alg, tam, semente, cena.ultimo_status])
					continue
				var t: Dictionary = cena.ultimos_tempos_us
				f.store_line("%s,%d,%d,%d,%d,%.3f,%.3f,%.3f,%.3f" % [alg, tam.x, tam.y, r, semente,
					t["processo"] / 1000.0, t["leitura"] / 1000.0, t["desenho"] / 1000.0, t["total"] / 1000.0])
	f.close()
	print("latências em ", saida)
	quit()
