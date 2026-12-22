@tool
extends EditorPlugin

func _enable_plugin() -> void:
	add_autoload_singleton("Companion", "res://addons/retro_companion/companion.gd")

func _disable_plugin() -> void:
	remove_autoload_singleton("Companion")
