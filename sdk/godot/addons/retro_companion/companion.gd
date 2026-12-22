extends Node
## The game's side of the Retro Companion link (Godot 4). MIT licence, see sdk/README.md.
##
## Switch the plugin on in Project > Project Settings > Plugins and call it from anywhere:
##     Companion.unlock("first_light")
## Without the companion every call only remembers what was earned (user://retro_companion.json), and
## the companion hears of it the next time the game is started from there.

signal connected                ## the companion has answered
signal refused(message: String) ## it did not accept a message: the text says why (for you, not for the player)

const FILE := "user://retro_companion.json"
const QUEUE := 200              # messages kept while the companion is slow to answer

var version := ""               ## your game's version, shown nowhere yet
var active := false             ## true once the companion has answered
var earned: Array = []          ## ids of the achievements earned so far
var steps: Array = []           ## ids of the steps done so far

var _link := ""
var _http: HTTPRequest
var _queue: Array[Dictionary] = []
var _busy := false
var _misses := 0

func _ready() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS     # a paused game still reports
	_load()
	_link = _address()
	if _link == "":
		return
	_http = HTTPRequest.new()
	_http.timeout = 5.0
	_http.request_completed.connect(_answered)
	add_child(_http)
	_queue.push_front({"type": "hello", "version": version, "earned": earned.duplicate(), "steps": steps.duplicate()})
	_next()

## An achievement is earned. Safe to call again and again.
func unlock(id: String) -> void:
	if id in earned:
		return
	earned.append(id)
	_save()
	_send({"type": "achievement", "id": id})

## How far a counted achievement is ("count" in the description). It is earned when it gets there.
func progress(id: String, value: int) -> void:
	_send({"type": "achievement", "id": id, "value": value})

## A step of the walkthrough is done.
func step(id: String) -> void:
	if id in steps:
		return
	steps.append(id)
	_save()
	_send({"type": "step", "id": id})

## What the overlay shows (fields in sdk/README.md) and the one line in the library ("Level 3 · the mill").
func display(view: Dictionary, summary := "") -> void:
	_send({"type": "show", "view": view, "summary": summary})

## A line for the overlay's log.
func note(text: String) -> void:
	_send({"type": "log", "text": text})

## The player has saved the game.
func saved(text := "") -> void:
	_send({"type": "save", "text": text})

## Play time stands still while this is on.
func paused(on: bool) -> void:
	_send({"type": "pause", "on": on})

## The game has been finished.
func finished() -> void:
	_send({"type": "finished"})

func _address() -> String:
	if OS.has_feature("web"):       # exported for the web: the page's own address holds the link
		var path = JavaScriptBridge.eval("(location.pathname.match(/^\\/g\\/[^\\/]+/) || [''])[0]", true)
		return "" if path == null or str(path) == "" else str(JavaScriptBridge.eval("location.origin", true)) + str(path)
	return OS.get_environment("RC_LINK")

func _send(message: Dictionary) -> void:
	if _http == null:
		return
	if message.type == "show":      # only the newest picture of the game matters
		_queue = _queue.filter(func(m): return m.type != "show" or m == _queue[0])
	if _queue.size() < QUEUE:
		_queue.append(message)
	_next()

func _next() -> void:
	if _busy or _queue.is_empty():
		return
	_busy = true
	if _http.request(_link + "/rc/event", ["Content-Type: application/json"], HTTPClient.METHOD_POST,
			JSON.stringify(_queue[0])) != OK:
		_answered.call_deferred(HTTPRequest.RESULT_CANT_CONNECT, 0, PackedStringArray(), PackedByteArray())

func _answered(result: int, code: int, _headers: PackedStringArray, body: PackedByteArray) -> void:
	_busy = false
	if result != HTTPRequest.RESULT_SUCCESS or code == 404:
		_misses += 1
		if _misses >= 3:            # it is gone: the game goes on without it
			active = false
			_queue.clear()
			_http.queue_free()
			_http = null
			return
		get_tree().create_timer(1.0, true, false, true).timeout.connect(_next)
		return
	_misses = 0
	_queue.pop_front()
	if code == 200:
		if not active:
			active = true
			connected.emit()
	else:
		var answer = JSON.parse_string(body.get_string_from_utf8())
		var why: String = str(answer.get("error", "")) if answer is Dictionary else ""
		push_warning("Retro Companion: " + why)
		refused.emit(why)
	_next()

func _load() -> void:
	if not FileAccess.file_exists(FILE):
		return
	var d = JSON.parse_string(FileAccess.get_file_as_string(FILE))
	if d is Dictionary:
		earned = d.get("earned", []) if d.get("earned") is Array else []
		steps = d.get("steps", []) if d.get("steps") is Array else []

func _save() -> void:
	var f := FileAccess.open(FILE, FileAccess.WRITE)
	if f:
		f.store_string(JSON.stringify({"earned": earned, "steps": steps}))
