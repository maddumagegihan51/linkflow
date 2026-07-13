import bpy

addon_keymaps = []


def register():
    from . import properties
    properties.register()

    from . import preferences
    preferences.register()

    from . import utils
    utils.register()

    from . import operators
    operators.register()

    from . import ui
    ui.register()

    wm = bpy.context.window_manager
    addon_kc = wm.keyconfigs.addon
    if addon_kc:
        prefs = bpy.context.preferences.addons[__package__].preferences
        key = prefs.pie_menu_key
        event = prefs.pie_menu_event
        km = addon_kc.keymaps.new(name="Window", space_type='EMPTY')
        kmi = km.keymap_items.new("wm.call_menu_pie", key, event)
        kmi.properties.name = "OBJECT_MT_LinkFlow_pie"
        addon_keymaps.append((km, kmi))


def unregister():
    from . import ui
    ui.unregister()

    from . import operators
    operators.unregister()

    from . import utils
    utils.unregister()

    from . import preferences
    preferences.unregister()

    from . import properties
    properties.unregister()

    for km, kmi in addon_keymaps:
        km.keymap_items.remove(kmi)
    addon_keymaps.clear()


if __name__ == "__main__":
    register()
