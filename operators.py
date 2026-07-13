import bpy
import os
from bpy.props import BoolProperty, StringProperty

from . import utils


_original_file = ""


def _get_selected_lib(context):
    settings = context.scene.linkflow
    idx = settings.selected_library_index
    libs = list(bpy.data.libraries)
    if 0 <= idx < len(libs):
        return libs[idx]
    return _get_library_from_context(context)


def _resolve_lib(context, lib_name=""):
    if lib_name:
        lib = bpy.data.libraries.get(lib_name)
        if lib:
            return lib
    return _get_selected_lib(context)


def _get_library_from_context(context):
    obj = context.active_object
    if not obj:
        return None
    if obj.instance_collection and obj.instance_collection.library:
        return obj.instance_collection.library
    if obj.library:
        return obj.library
    if obj.override_library and obj.override_library.reference:
        return obj.override_library.reference.library
    return None


# ===========================================================================
# LIBRARY OPERATORS
# ===========================================================================

class LINKFLOW_OT_select_library(bpy.types.Operator):
    bl_idname = "linkflow.select_library"
    bl_label = "Select Library"
    bl_description = "Select a library from the list"

    lib_index: bpy.props.IntProperty()

    def execute(self, context):
        context.scene.linkflow.selected_library_index = self.lib_index
        return {'FINISHED'}


class LINKFLOW_OT_reload_selected(bpy.types.Operator):
    bl_idname = "linkflow.reload_selected"
    bl_label = "Reload Selected Library"
    bl_description = "Reload the selected library"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        if not lib:
            self.report({'WARNING'}, "No library selected")
            return {'CANCELLED'}
        lib.reload()
        self.report({'INFO'}, f"Reloaded: {lib.name}")
        return {'FINISHED'}


class LINKFLOW_OT_reload_all(bpy.types.Operator):
    bl_idname = "linkflow.reload_all"
    bl_label = "Reload All Libraries"
    bl_description = "Reload every linked library"

    def execute(self, context):
        count = 0
        for lib in bpy.data.libraries:
            lib.reload()
            count += 1
        self.report({'INFO'}, f"Reloaded {count} libraries")
        return {'FINISHED'}


class LINKFLOW_OT_open_linked(bpy.types.Operator):
    bl_idname = "linkflow.open_linked"
    bl_label = "Open Linked Library"
    bl_description = "Open the linked library file"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        if not lib:
            self.report({'WARNING'}, "No library selected")
            return {'CANCELLED'}

        abs_path = bpy.path.abspath(lib.filepath)
        if not os.path.exists(abs_path):
            self.report({'ERROR'}, f"File not found: {abs_path}")
            return {'CANCELLED'}

        prefs = context.preferences.addons[__package__].preferences

        if bpy.data.filepath:
            global _original_file
            _original_file = bpy.data.filepath

        if prefs.autosave_before_open and bpy.data.filepath:
            bpy.ops.wm.save_mainfile()

        utils.add_to_recent(lib.name)

        bpy.ops.wm.open_mainfile(filepath=abs_path)

        return {'FINISHED'}


class LINKFLOW_OT_return_to_original(bpy.types.Operator):
    bl_idname = "linkflow.return_to_original"
    bl_label = "Return to Original Project"
    bl_description = "Return to the original project file"

    @classmethod
    def poll(cls, context):
        return bool(_original_file)

    def execute(self, context):
        global _original_file

        for lib in bpy.data.libraries:
            if lib.get("linkflow_owner") == utils.USER_NAME:
                del lib["linkflow_owner"]

        prefs = context.preferences.addons[__package__].preferences
        if prefs.autosave_before_open:
            bpy.ops.wm.save_mainfile()

        if _original_file and os.path.exists(_original_file):
            path = _original_file
            _original_file = ""
            bpy.ops.wm.open_mainfile(filepath=path)
        else:
            self.report({'WARNING'}, "No original file tracked to return to")
            _original_file = ""

        return {'FINISHED'}


class LINKFLOW_OT_copy_path(bpy.types.Operator):
    bl_idname = "linkflow.copy_path"
    bl_label = "Copy Library File Path"
    bl_description = "Copy the library's absolute path to the clipboard"

    full_path: BoolProperty(default=False)
    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        if lib:
            path = bpy.path.abspath(lib.filepath) if self.full_path else lib.filepath
            utils.copy_to_clipboard(path)
            self.report({'INFO'}, f"Copied: {path}")
        return {'FINISHED'}


class LINKFLOW_OT_toggle_favorite(bpy.types.Operator):
    bl_idname = "linkflow.toggle_favorite"
    bl_label = "Toggle Favorite"
    bl_description = "Mark or unmark this library as a favorite"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        if lib:
            current = lib.get("linkflow_favorite", False)
            lib["linkflow_favorite"] = not current
            self.report({'INFO'}, f"{'Favorited' if not current else 'Unfavorited'}: {lib.name}")
        return {'FINISHED'}


class LINKFLOW_OT_toggle_pin(bpy.types.Operator):
    bl_idname = "linkflow.toggle_pin"
    bl_label = "Toggle Pin"
    bl_description = "Pin or unpin this library"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        if lib:
            current = lib.get("linkflow_pinned", False)
            lib["linkflow_pinned"] = not current
            self.report({'INFO'}, f"{'Pinned' if not current else 'Unpinned'}: {lib.name}")
        return {'FINISHED'}


# ===========================================================================
# PATH OPERATORS
# ===========================================================================

class LINKFLOW_OT_validate_paths(bpy.types.Operator):
    bl_idname = "linkflow.validate_paths"
    bl_label = "Validate Relative Paths"
    bl_description = "Validate that relative library paths resolve correctly"

    def execute(self, context):
        invalid = []
        for lib in bpy.data.libraries:
            if not os.path.isabs(lib.filepath):
                if not utils.validate_path(lib.filepath):
                    invalid.append(lib.name)
        if invalid:
            self.report({'WARNING'}, f"{len(invalid)} invalid relative paths")
        else:
            self.report({'INFO'}, "All relative paths valid")
        return {'FINISHED'}


class LINKFLOW_OT_repair_paths(bpy.types.Operator):
    bl_idname = "linkflow.repair_paths"
    bl_label = "Repair Relative Paths"
    bl_description = "Attempt to repair broken relative paths"

    def execute(self, context):
        root = bpy.path.abspath("//")
        fixed = 0
        for lib in bpy.data.libraries:
            abs_path = bpy.path.abspath(lib.filepath)
            if not os.path.exists(abs_path) and not os.path.isabs(lib.filepath):
                fname = os.path.basename(abs_path)
                for dirpath, dirnames, filenames in os.walk(root):
                    if fname in filenames:
                        rel = bpy.path.relpath(os.path.join(dirpath, fname), os.path.dirname(bpy.data.filepath))
                        lib.filepath = rel.replace("\\", "/")
                        fixed += 1
                        break
        self.report({'INFO'}, f"Repaired {fixed} paths")
        return {'FINISHED'}


class LINKFLOW_OT_detect_duplicates(bpy.types.Operator):
    bl_idname = "linkflow.detect_duplicates"
    bl_label = "Detect Duplicate Paths"
    bl_description = "Find libraries pointing to the same file"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        if stats['duplicates']:
            lines = [f"Duplicates found in {len(stats['duplicates'])} paths:"]
            for path, names in stats['duplicates'].items():
                lines.append(f"  {path}: {', '.join(names)}")
            self.report({'WARNING'}, f"{len(stats['duplicates'])} duplicate paths found")
        else:
            self.report({'INFO'}, "No duplicate paths detected")
        return {'FINISHED'}


# ===========================================================================
# EDIT OPERATORS
# ===========================================================================

class LINKFLOW_OT_edit_linked(bpy.types.Operator):
    bl_idname = "linkflow.edit_linked"
    bl_label = "Edit Linked Library"
    bl_description = "Open the linked library for editing with ownership tracking"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        obj = context.active_object
        lib = None
        if obj.instance_collection and obj.instance_collection.library:
            lib = obj.instance_collection.library
        elif obj.library:
            lib = obj.library
        elif obj.override_library and obj.override_library.reference:
            lib = obj.override_library.reference.library

        if not lib:
            self.report({'WARNING'}, "Active object is not linked")
            return {'CANCELLED'}

        current_owner = lib.get("linkflow_owner", "")
        if current_owner and current_owner != utils.USER_NAME:
            self.report({'WARNING'}, f"Library locked by: {current_owner}")
            return {'CANCELLED'}

        lib["linkflow_owner"] = utils.USER_NAME

        prefs = context.preferences.addons[__package__].preferences
        abs_path = bpy.path.abspath(lib.filepath)

        if not os.path.exists(abs_path):
            self.report({'ERROR'}, f"File not found: {abs_path}")
            return {'CANCELLED'}

        if bpy.data.filepath:
            global _original_file
            _original_file = bpy.data.filepath

        if prefs.autosave_before_open and bpy.data.filepath:
            bpy.ops.wm.save_mainfile()

        utils.add_to_recent(lib.name)

        bpy.ops.wm.open_mainfile(filepath=abs_path)

        return {'FINISHED'}


class LINKFLOW_OT_link_file(bpy.types.Operator):
    bl_idname = "linkflow.link_file"
    bl_label = "Link File"
    bl_description = "Open Blender's link dialog to link data from another blend file"

    def execute(self, context):
        bpy.ops.wm.link('INVOKE_DEFAULT')
        return {'FINISHED'}


# ===========================================================================
# OVERRIDE OPERATORS
# ===========================================================================

class LINKFLOW_OT_view_overrides(bpy.types.Operator):
    bl_idname = "linkflow.view_overrides"
    bl_label = "View All Overrides"
    bl_description = "Select all override objects in the scene"

    def execute(self, context):
        bpy.ops.object.select_all(action='DESELECT')
        count = 0
        for obj in bpy.data.objects:
            if obj.override_library:
                obj.select_set(True)
                count += 1
        if count:
            context.view_layer.objects.active = next((o for o in bpy.data.objects if o.override_library), None)
        self.report({'INFO'}, f"Selected {count} override objects")
        return {'FINISHED'}


class LINKFLOW_OT_find_missing_overrides(bpy.types.Operator):
    bl_idname = "linkflow.find_missing_overrides"
    bl_label = "Find Missing Overrides"
    bl_description = "Select override objects with broken data references"

    def execute(self, context):
        broken = utils.find_broken_overrides()
        bpy.ops.object.select_all(action='DESELECT')
        for obj in broken:
            obj.select_set(True)
        if broken:
            context.view_layer.objects.active = broken[0]
        self.report({'INFO'}, f"Found {len(broken)} broken overrides")
        return {'FINISHED'}


class LINKFLOW_OT_create_override(bpy.types.Operator):
    bl_idname = "linkflow.create_override"
    bl_label = "Create Library Override"
    bl_description = "Create an override for the active linked object"
    bl_options = {'REGISTER', 'UNDO'}

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        if not obj:
            return False
        if obj.override_library:
            return False
        if obj.library is not None:
            return True
        if obj.instance_collection and obj.instance_collection.library:
            return True
        return False

    def execute(self, context):
        obj = context.active_object
        if not obj:
            self.report({'WARNING'}, "No active object")
            return {'CANCELLED'}

        if obj.library is None and not (obj.instance_collection and obj.instance_collection.library):
            self.report({'WARNING'}, "Active object is not linked")
            return {'CANCELLED'}

        if obj.override_library:
            self.report({'WARNING'}, f"{obj.name} is already overridden")
            return {'CANCELLED'}

        outliner_area = None
        outliner_region = None
        for area in context.screen.areas:
            if area.type == 'OUTLINER':
                outliner_area = area
                for region in area.regions:
                    if region.type == 'WINDOW':
                        outliner_region = region
                        break
                break

        if not outliner_area or not outliner_region:
            self.report({'WARNING'}, "An Outliner editor must be open!")
            return {'CANCELLED'}

        if context.selected_objects and context.area.type == 'VIEW_3D':
            with context.temp_override(area=outliner_area, region=outliner_region):
                try:
                    bpy.ops.outliner.show_active()
                except Exception:
                    pass

        with context.temp_override(area=outliner_area, region=outliner_region):
            try:
                bpy.ops.outliner.liboverride_operation(
                    type='OVERRIDE_LIBRARY_CREATE_HIERARCHY',
                    selection_set='SELECTED'
                )
                self.report({'INFO'}, f"Override created: {obj.name}")
                return {'FINISHED'}
            except Exception as e:
                self.report({'ERROR'}, f"Override failed: {e}")
                return {'CANCELLED'}


class LINKFLOW_OT_remove_override(bpy.types.Operator):
    bl_idname = "linkflow.remove_override"
    bl_label = "Remove Override"
    bl_description = "Remove override from the active object (convert to local)"

    @classmethod
    def poll(cls, context):
        obj = context.active_object
        return obj and obj.override_library

    def execute(self, context):
        obj = context.active_object
        try:
            bpy.ops.object.override_library_remove()
            self.report({'INFO'}, f"Override removed from {obj.name}")
        except Exception as e:
            self.report({'ERROR'}, str(e))
        return {'FINISHED'}


class LINKFLOW_OT_repair_broken_overrides(bpy.types.Operator):
    bl_idname = "linkflow.repair_broken_overrides"
    bl_label = "Repair Broken Overrides"
    bl_description = "Reload libraries for broken override objects to restore their data"

    def execute(self, context):
        broken = utils.find_broken_overrides()
        reloaded_libs = set()
        for obj in broken:
            lib = None
            if obj.override_library and obj.override_library.reference:
                lib = obj.override_library.reference.library
            if lib and lib.name not in reloaded_libs:
                try:
                    lib.reload()
                    reloaded_libs.add(lib.name)
                except Exception:
                    pass
        if reloaded_libs:
            self.report({'INFO'}, f"Reloaded {len(reloaded_libs)} libraries to repair overrides")
        else:
            self.report({'WARNING'}, "No repairable overrides found")
        return {'FINISHED'}


class LINKFLOW_OT_sync_overrides(bpy.types.Operator):
    bl_idname = "linkflow.sync_overrides"
    bl_label = "Sync Overrides"
    bl_description = "Reload all libraries to sync overrides with their sources"

    def execute(self, context):
        override_libs = set()
        for obj in bpy.data.objects:
            if obj.override_library and obj.override_library.reference:
                override_libs.add(obj.override_library.reference.library)
        for coll in bpy.data.collections:
            if coll.override_library and coll.override_library.reference:
                override_libs.add(coll.override_library.reference.library)

        if not override_libs:
            self.report({'INFO'}, "No override libraries to sync")
            return {'FINISHED'}

        for lib in override_libs:
            lib.reload()

        self.report({'INFO'}, f"Reloaded {len(override_libs)} libraries to sync overrides")
        return {'FINISHED'}


class LINKFLOW_OT_select_overrides(bpy.types.Operator):
    bl_idname = "linkflow.select_overrides"
    bl_label = "Select Override Objects"
    bl_description = "Select all override objects from the selected library"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        bpy.ops.object.select_all(action='DESELECT')
        count = 0
        for obj in bpy.data.objects:
            if obj.override_library and obj.override_library.reference:
                if obj.override_library.reference.library == lib:
                    obj.select_set(True)
                    count += 1
        self.report({'INFO'}, f"Selected {count} overrides from {lib.name}")
        return {'FINISHED'}


class LINKFLOW_OT_highlight_overrides(bpy.types.Operator):
    bl_idname = "linkflow.highlight_overrides"
    bl_label = "Highlight Override Objects"
    bl_description = "Show override statistics for the selected library"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        lib = _resolve_lib(context, self.lib_name)
        overrides = utils.get_library_overrides(lib)
        obj_overrides = [o for o in overrides if isinstance(o, bpy.types.Object)]
        coll_overrides = [o for o in overrides if isinstance(o, bpy.types.Collection)]
        self.report({'INFO'}, f"{lib.name}: {len(obj_overrides)} object + {len(coll_overrides)} collection overrides")
        return {'FINISHED'}


# ===========================================================================
# REPAIR OPERATORS
# ===========================================================================

class LINKFLOW_OT_locate_missing(bpy.types.Operator):
    bl_idname = "linkflow.locate_missing"
    bl_label = "Locate Missing Libraries"
    bl_description = "Find and report all missing libraries"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        missing = [d for d in stats['library_details'] if not d['exists']]
        if missing:
            for d in missing:
                self.report({'WARNING'}, f"Missing: {d['name']} -> {d['abs_path']}")
        else:
            self.report({'INFO'}, "No missing libraries")
        return {'FINISHED'}


class LINKFLOW_OT_auto_search_folder(bpy.types.Operator):
    bl_idname = "linkflow.auto_search_folder"
    bl_label = "Auto Search Project Folder"
    bl_description = "Search the project folder for missing library files"

    def execute(self, context):
        root = bpy.path.abspath("//")
        if not root:
            self.report({'ERROR'}, "Save the project file first")
            return {'CANCELLED'}

        stats = utils.get_scene_statistics()
        missing = [d for d in stats['library_details'] if not d['exists']]
        found = 0

        for d in missing:
            fname = os.path.basename(d['abs_path'])
            for dirpath, dirnames, filenames in os.walk(root):
                if fname in filenames:
                    lib = bpy.data.libraries.get(d['name'])
                    if lib:
                        new_path = os.path.join(dirpath, fname)
                        lib.filepath = bpy.path.relpath(new_path)
                        found += 1
                    break

        self.report({'INFO'}, f"Found and relinked {found} libraries")
        return {'FINISHED'}


class LINKFLOW_OT_repair_references(bpy.types.Operator):
    bl_idname = "linkflow.repair_references"
    bl_label = "Repair Missing References"
    bl_description = "Attempt to re-link missing library references by searching the project folder"

    def execute(self, context):
        root = bpy.path.abspath("//")
        if not root:
            self.report({'ERROR'}, "Save the project file first")
            return {'CANCELLED'}

        stats = utils.get_scene_statistics()
        repaired = 0
        for d in stats['library_details']:
            if not d['exists']:
                fname = os.path.basename(d['abs_path'])
                for dirpath, dirnames, filenames in os.walk(root):
                    if fname in filenames:
                        lib = bpy.data.libraries.get(d['name'])
                        if lib:
                            new_path = os.path.join(dirpath, fname)
                            lib.filepath = bpy.path.relpath(new_path)
                            repaired += 1
                        break
        self.report({'INFO'}, f"Repaired {repaired} missing references")
        return {'FINISHED'}


class LINKFLOW_OT_repair_broken_paths(bpy.types.Operator):
    bl_idname = "linkflow.repair_broken_paths"
    bl_label = "Repair Broken Paths"
    bl_description = "Attempt to fix broken library paths"

    def execute(self, context):
        root = bpy.path.abspath("//")
        if not root:
            self.report({'ERROR'}, "Save the project file first")
            return {'CANCELLED'}

        fixed = 0
        for lib in bpy.data.libraries:
            abs_path = bpy.path.abspath(lib.filepath)
            if not os.path.exists(abs_path):
                fname = os.path.basename(abs_path)
                for dirpath, dirnames, filenames in os.walk(root):
                    if fname in filenames:
                        rel = bpy.path.relpath(os.path.join(dirpath, fname), os.path.dirname(bpy.data.filepath))
                        lib.filepath = rel.replace("\\", "/")
                        fixed += 1
                        break

        self.report({'INFO'}, f"Repaired {fixed} broken paths")
        return {'FINISHED'}


class LINKFLOW_OT_repair_duplicates(bpy.types.Operator):
    bl_idname = "linkflow.repair_duplicates"
    bl_label = "Repair Duplicate References"
    bl_description = "Remove duplicate library references"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        removed = 0
        for path, names in stats['duplicates'].items():
            keep = names[0]
            for name in names[1:]:
                lib = bpy.data.libraries.get(name)
                if lib:
                    bpy.data.libraries.remove(lib)
                    removed += 1
        self.report({'INFO'}, f"Removed {removed} duplicate references")
        return {'FINISHED'}


class LINKFLOW_OT_validate_files(bpy.types.Operator):
    bl_idname = "linkflow.validate_files"
    bl_label = "Validate File Existence"
    bl_description = "Verify all linked library files exist"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        missing = [d for d in stats['library_details'] if not d['exists']]
        total = stats['total_libraries']
        valid = total - len(missing)
        self.report({'INFO'}, f"{valid}/{total} files valid, {len(missing)} missing")
        return {'FINISHED'}


class LINKFLOW_OT_verify_linked(bpy.types.Operator):
    bl_idname = "linkflow.verify_linked"
    bl_label = "Verify Linked Files"
    bl_description = "Comprehensive check of all linked files"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        issues = []
        if stats['missing']:
            issues.append(f"{stats['missing']} missing")
        if stats['broken']:
            issues.append(f"{stats['broken']} broken")
        if stats['duplicates']:
            issues.append(f"{len(stats['duplicates'])} duplicates")
        if stats['unused_libraries']:
            issues.append(f"{len(stats['unused_libraries'])} unused")

        if issues:
            self.report({'WARNING'}, f"Issues: {', '.join(issues)}")
        else:
            self.report({'INFO'}, "All linked files verified OK")
        return {'FINISHED'}


# ===========================================================================
# REPORT OPERATORS
# ===========================================================================

def _write_report(context, text, title="LinkFlow Report"):
    if title in bpy.data.texts:
        bpy.data.texts.remove(bpy.data.texts[title])
    text_block = bpy.data.texts.new(title)
    text_block.write(text)
    return text_block


class LINKFLOW_OT_report_library(bpy.types.Operator):
    bl_idname = "linkflow.report_library"
    bl_label = "Generate Library Report"
    bl_description = "Generate a complete library inventory report"

    def execute(self, context):
        text = utils.generate_library_report()
        _write_report(context, text, "LinkFlow_Library_Report")
        prefs = context.preferences.addons[__package__].preferences
        if prefs.default_report_format == 'CSV':
            csv_text = utils.generate_csv_report('LIBRARY')
            _write_report(context, csv_text, "LinkFlow_Library_Report_CSV")
        self.report({'INFO'}, "Library report generated")
        return {'FINISHED'}


class LINKFLOW_OT_report_health(bpy.types.Operator):
    bl_idname = "linkflow.report_health"
    bl_label = "Generate Health Report"
    bl_description = "Generate a library health report"

    def execute(self, context):
        text = utils.generate_health_report()
        _write_report(context, text, "LinkFlow_Health_Report")
        prefs = context.preferences.addons[__package__].preferences
        if prefs.default_report_format == 'CSV':
            csv_text = utils.generate_csv_report('HEALTH')
            _write_report(context, csv_text, "LinkFlow_Health_Report_CSV")
        self.report({'INFO'}, "Health report generated")
        return {'FINISHED'}


class LINKFLOW_OT_report_missing(bpy.types.Operator):
    bl_idname = "linkflow.report_missing"
    bl_label = "Generate Missing File Report"
    bl_description = "Generate a report of missing library files"

    def execute(self, context):
        text = utils.generate_missing_report()
        _write_report(context, text, "LinkFlow_Missing_Report")
        self.report({'INFO'}, "Missing file report generated")
        return {'FINISHED'}


class LINKFLOW_OT_report_overrides(bpy.types.Operator):
    bl_idname = "linkflow.report_overrides"
    bl_label = "Generate Override Report"
    bl_description = "Generate an override status report"

    def execute(self, context):
        text = utils.generate_override_report()
        _write_report(context, text, "LinkFlow_Override_Report")
        prefs = context.preferences.addons[__package__].preferences
        if prefs.default_report_format == 'CSV':
            csv_text = utils.generate_csv_report('OVERRIDE')
            _write_report(context, csv_text, "LinkFlow_Override_Report_CSV")
        self.report({'INFO'}, "Override report generated")
        return {'FINISHED'}


class LINKFLOW_OT_report_dependency(bpy.types.Operator):
    bl_idname = "linkflow.report_dependency"
    bl_label = "Generate Dependency Report"
    bl_description = "Generate a dependency analysis report"

    def execute(self, context):
        text = utils.generate_dependency_report()
        _write_report(context, text, "LinkFlow_Dependency_Report")
        prefs = context.preferences.addons[__package__].preferences
        if prefs.default_report_format == 'CSV':
            csv_text = utils.generate_csv_report('DEPENDENCY')
            _write_report(context, csv_text, "LinkFlow_Dependency_Report_CSV")
        self.report({'INFO'}, "Dependency report generated")
        return {'FINISHED'}


class LINKFLOW_OT_report_summary(bpy.types.Operator):
    bl_idname = "linkflow.report_summary"
    bl_label = "Generate Project Summary"
    bl_description = "Generate an overall project summary"

    def execute(self, context):
        text = utils.generate_project_summary()
        _write_report(context, text, "LinkFlow_Project_Summary")
        self.report({'INFO'}, "Project summary generated")
        return {'FINISHED'}


class LINKFLOW_OT_export_csv(bpy.types.Operator):
    bl_idname = "linkflow.export_csv"
    bl_label = "Export CSV Report"
    bl_description = "Export library data as CSV"

    report_type: StringProperty(default='LIBRARY')

    def execute(self, context):
        csv_text = utils.generate_csv_report(self.report_type)
        name = f"LinkFlow_{self.report_type}_Report_CSV"
        _write_report(context, csv_text, name)
        self.report({'INFO'}, f"CSV {self.report_type} report generated")
        return {'FINISHED'}


class LINKFLOW_OT_export_text(bpy.types.Operator):
    bl_idname = "linkflow.export_text"
    bl_label = "Export Text Report"
    bl_description = "Export library data as formatted text"

    report_type: StringProperty(default='LIBRARY')

    def execute(self, context):
        generators = {
            'LIBRARY': utils.generate_library_report,
            'HEALTH': utils.generate_health_report,
            'MISSING': utils.generate_missing_report,
            'OVERRIDE': utils.generate_override_report,
            'DEPENDENCY': utils.generate_dependency_report,
            'SUMMARY': utils.generate_project_summary,
        }
        gen = generators.get(self.report_type, utils.generate_library_report)
        text = gen()
        name = f"LinkFlow_{self.report_type}_Report"
        _write_report(context, text, name)
        self.report({'INFO'}, f"Text {self.report_type} report generated")
        return {'FINISHED'}


# ===========================================================================
# BATCH OPERATORS
# ===========================================================================

class LINKFLOW_OT_batch_remove_unused(bpy.types.Operator):
    bl_idname = "linkflow.batch_remove_unused"
    bl_label = "Remove Multiple Unused Libraries"
    bl_description = "Remove all libraries that have no active references"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        removed = 0
        for name in stats['unused_libraries']:
            lib = bpy.data.libraries.get(name)
            if lib:
                bpy.data.libraries.remove(lib)
                removed += 1
        self.report({'INFO'}, f"Removed {removed} unused libraries")
        return {'FINISHED'}


class LINKFLOW_OT_batch_open(bpy.types.Operator):
    bl_idname = "linkflow.batch_open"
    bl_label = "Batch Open Libraries"
    bl_description = "Show file paths for all library files"

    def execute(self, context):
        paths = []
        for lib in bpy.data.libraries:
            abs_path = bpy.path.abspath(lib.filepath)
            if os.path.exists(abs_path):
                paths.append(abs_path)
        if paths:
            self.report({'INFO'}, f"{len(paths)} library paths available")
        else:
            self.report({'WARNING'}, "No valid library paths found")
        return {'FINISHED'}


class LINKFLOW_OT_batch_refresh(bpy.types.Operator):
    bl_idname = "linkflow.batch_refresh"
    bl_label = "Batch Refresh"
    bl_description = "Refresh all library information and UI"

    def execute(self, context):
        for lib in bpy.data.libraries:
            try:
                lib.reload()
            except Exception:
                pass
        context.scene.linkflow.library_list_version += 1
        self.report({'INFO'}, "Library cache refreshed")
        return {'FINISHED'}


class LINKFLOW_OT_batch_diagnostics(bpy.types.Operator):
    bl_idname = "linkflow.batch_diagnostics"
    bl_label = "Batch Diagnostics"
    bl_description = "Run a comprehensive diagnostic on all libraries"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        issues = []
        if stats['missing']:
            issues.append(f"Missing: {stats['missing']}")
        if stats['broken']:
            issues.append(f"Broken: {stats['broken']}")
        if stats['duplicates']:
            issues.append(f"Duplicates: {len(stats['duplicates'])} paths")
        if stats['unused_libraries']:
            issues.append(f"Unused: {len(stats['unused_libraries'])}")
        if stats['absolute_paths']:
            issues.append(f"Absolute paths: {stats['absolute_paths']}")

        if issues:
            self.report({'WARNING'}, f"Diagnostics: {' | '.join(issues)}")
        else:
            self.report({'INFO'}, "No issues detected")
        return {'FINISHED'}


class LINKFLOW_OT_batch_validate(bpy.types.Operator):
    bl_idname = "linkflow.batch_validate"
    bl_label = "Batch Validate"
    bl_description = "Validate all libraries and report results"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        valid = 0
        invalid = 0
        for d in stats['library_details']:
            if d['exists']:
                valid += 1
            else:
                invalid += 1
        self.report({'INFO'}, f"Valid: {valid}, Invalid: {invalid}")
        return {'FINISHED'}


# ===========================================================================
# HEALTH CHECK OPERATORS
# ===========================================================================

class LINKFLOW_OT_health_check(bpy.types.Operator):
    bl_idname = "linkflow.health_check"
    bl_label = "Library Health Check"
    bl_description = "Run a comprehensive health check on all libraries"

    def execute(self, context):
        stats = utils.get_scene_statistics()
        score = utils.get_project_health_score()
        issues = []

        if stats['missing']:
            issues.append(f"{stats['missing']} missing")
        if stats['broken']:
            issues.append(f"{stats['broken']} broken")
        if stats['duplicates']:
            issues.append(f"{len(stats['duplicates'])} duplicate paths")
        if stats['unused_libraries']:
            issues.append(f"{len(stats['unused_libraries'])} unused")
        if stats['absolute_paths']:
            issues.append(f"{stats['absolute_paths']} absolute paths")

        text = utils.generate_health_report()
        _write_report(context, text, "LinkFlow_Health_Check")

        if issues:
            self.report({'WARNING'}, f"Health: {score}% | Issues: {', '.join(issues)}")
        else:
            self.report({'INFO'}, f"Health: {score}% | All libraries healthy")
        return {'FINISHED'}


class LINKFLOW_OT_one_click_health(bpy.types.Operator):
    bl_idname = "linkflow.one_click_health"
    bl_label = "One-Click Health Report"
    bl_description = "Generate a complete health report and show it"

    def execute(self, context):
        text = utils.generate_health_report()
        text += "\n" + utils.generate_missing_report()
        text += "\n" + utils.generate_override_report()
        text += "\n" + utils.generate_dependency_report()
        text += "\n" + utils.generate_project_summary()
        _write_report(context, text, "LinkFlow_Complete_Health_Report")
        self.report({'INFO'}, "Complete health report generated")
        return {'FINISHED'}


# ===========================================================================
# SCENE ANALYSIS OPERATORS
# ===========================================================================

class LINKFLOW_OT_scene_analysis(bpy.types.Operator):
    bl_idname = "linkflow.scene_analysis"
    bl_label = "Run Scene Analysis"
    bl_description = "Analyze the current scene and show statistics"

    def execute(self, context):
        stats = utils.get_scene_statistics()

        most_used = None
        most_count = 0
        largest = None
        largest_size = 0

        for lib in bpy.data.libraries:
            deps = utils.get_dependency_info(lib)
            total = len(deps['objects']) + len(deps['collections']) + len(deps['instances']) + len(deps['overrides'])
            if total > most_count:
                most_count = total
                most_used = lib.name

            size = utils.get_library_file_size(lib)
            if size > largest_size:
                largest_size = size
                largest = lib.name

        text = f"{'='*60}\n  LINKFLOW - SCENE ANALYSIS\n{'='*60}\n\n"
        text += f"  Total Linked Libraries: {stats['total_libraries']}\n"
        text += f"  Total Linked Objects:   {stats['linked_objects']}\n"
        text += f"  Total Linked Collections: {stats['linked_collections']}\n"
        text += f"  Total Overrides:        {stats['total_overrides']}\n"
        text += f"  Total Instances:        {stats['total_instances']}\n"
        text += f"  Library Usage:          {stats['linked_objects'] + stats['linked_collections']} assets across {stats['total_libraries']} libs\n"

        if stats['total_libraries']:
            usage_pct = (stats['linked_objects'] + stats['linked_collections']) / stats['total_libraries']
            text += f"  Avg Assets per Library: {usage_pct:.1f}\n"

        if most_used:
            text += f"  Most Used Library:      {most_used} ({most_count} refs)\n"
        if largest:
            text += f"  Largest Library:        {largest} ({utils.format_file_size(largest_size)})\n"

        text += f"\n  Health Score: {utils.get_project_health_score()}%\n"

        _write_report(context, text, "LinkFlow_Scene_Analysis")
        self.report({'INFO'}, "Scene analysis complete")
        return {'FINISHED'}


# ===========================================================================
# SMART SEARCH OPERATOR
# ===========================================================================

class LINKFLOW_OT_smart_search(bpy.types.Operator):
    bl_idname = "linkflow.smart_search"
    bl_label = "Smart Search"
    bl_description = "Search across library names, objects, collections, and paths"

    query: StringProperty(name="Search Query", description="Search libraries by name, object, collection, file path, or folder")

    def execute(self, context):
        if not self.query.strip():
            self.report({'INFO'}, "Enter a search query")
            return {'CANCELLED'}

        results = utils.smart_search(self.query)
        if results:
            names = ", ".join([lib.name for lib in results[:10]])
            if len(results) > 10:
                names += f" ... and {len(results) - 10} more"
            self.report({'INFO'}, f"Found {len(results)}: {names}")
        else:
            self.report({'INFO'}, f"No results for '{self.query}'")
        return {'FINISHED'}


# ===========================================================================
# REFRESH / UTILITY OPERATORS
# ===========================================================================

class LINKFLOW_OT_refresh_list(bpy.types.Operator):
    bl_idname = "linkflow.refresh_list"
    bl_label = "Refresh Library Information"
    bl_description = "Refresh the library list and all computed data"

    def execute(self, context):
        context.scene.linkflow.library_list_version += 1
        self.report({'INFO'}, "Library list refreshed")
        return {'FINISHED'}


class LINKFLOW_OT_edit_active(bpy.types.Operator):
    bl_idname = "linkflow.edit_active"
    bl_label = "Edit Active Library"
    bl_description = "Open the active object's library for editing"

    @classmethod
    def poll(cls, context):
        return context.active_object is not None

    def execute(self, context):
        return bpy.ops.linkflow.edit_linked()


class LINKFLOW_OT_edit_selected(bpy.types.Operator):
    bl_idname = "linkflow.edit_selected"
    bl_label = "Edit Selected Library"
    bl_description = "Open the selected library for editing"

    lib_name: StringProperty(default="")

    @classmethod
    def poll(cls, context):
        return len(bpy.data.libraries) > 0

    def execute(self, context):
        return bpy.ops.linkflow.open_linked()


# ===========================================================================
# SORT / FILTER OPERATORS
# ===========================================================================

class LINKFLOW_OT_set_sort(bpy.types.Operator):
    bl_idname = "linkflow.set_sort"
    bl_label = "Sort Libraries"
    bl_description = "Change the library sort order"

    sort_by: bpy.props.StringProperty()

    def execute(self, context):
        settings = context.scene.linkflow
        if settings.sort_by == self.sort_by:
            settings.sort_reverse = not settings.sort_reverse
        else:
            settings.sort_by = self.sort_by
            settings.sort_reverse = False
        return {'FINISHED'}


class LINKFLOW_OT_set_filter_status(bpy.types.Operator):
    bl_idname = "linkflow.set_filter_status"
    bl_label = "Filter by Status"
    bl_description = "Filter libraries by health status"

    filter_value: bpy.props.StringProperty()

    def execute(self, context):
        context.scene.linkflow.filter_status = self.filter_value
        return {'FINISHED'}


class LINKFLOW_OT_set_filter_path(bpy.types.Operator):
    bl_idname = "linkflow.set_filter_path"
    bl_label = "Filter by Path Type"
    bl_description = "Filter libraries by relative or absolute paths"

    filter_value: bpy.props.StringProperty()

    def execute(self, context):
        context.scene.linkflow.filter_path_type = self.filter_value
        return {'FINISHED'}


class LINKFLOW_OT_set_filter_type(bpy.types.Operator):
    bl_idname = "linkflow.set_filter_type"
    bl_label = "Filter by Library Type"
    bl_description = "Filter libraries by type"

    filter_value: bpy.props.StringProperty()

    def execute(self, context):
        context.scene.linkflow.filter_library_type = self.filter_value
        return {'FINISHED'}


class LINKFLOW_OT_set_dashboard_mode(bpy.types.Operator):
    bl_idname = "linkflow.set_dashboard_mode"
    bl_label = "Dashboard Mode"
    bl_description = "Switch dashboard view mode"

    mode: bpy.props.StringProperty()

    def execute(self, context):
        context.scene.linkflow.dashboard_mode = self.mode
        return {'FINISHED'}


# ===========================================================================
# CONTEXT MENU CALLBACK
# ===========================================================================

def linkflow_context_menu(self, context):
    layout = self.layout
    layout.separator()
    layout.operator("linkflow.edit_linked", text="Edit Linked Library", icon='LIBRARY_DATA_DIRECT')
    layout.operator("linkflow.return_to_original", text="Return to Project", icon='LIBRARY_DATA_OVERRIDE')
    layout.separator()
    layout.operator("linkflow.health_check", text="Library Health Check", icon='INFO')


# ===========================================================================
# REGISTRATION
# ===========================================================================

classes = (
    # Library
    LINKFLOW_OT_select_library,
    LINKFLOW_OT_reload_selected,
    LINKFLOW_OT_reload_all,
    LINKFLOW_OT_open_linked,
    LINKFLOW_OT_return_to_original,
    LINKFLOW_OT_copy_path,
    LINKFLOW_OT_toggle_favorite,
    LINKFLOW_OT_toggle_pin,
    # Path
    LINKFLOW_OT_validate_paths,
    LINKFLOW_OT_repair_paths,
    LINKFLOW_OT_detect_duplicates,
    # Edit
    LINKFLOW_OT_edit_linked,
    LINKFLOW_OT_link_file,
    # Override
    LINKFLOW_OT_view_overrides,
    LINKFLOW_OT_find_missing_overrides,
    LINKFLOW_OT_create_override,
    LINKFLOW_OT_remove_override,
    LINKFLOW_OT_repair_broken_overrides,
    LINKFLOW_OT_sync_overrides,
    LINKFLOW_OT_select_overrides,
    LINKFLOW_OT_highlight_overrides,
    # Repair
    LINKFLOW_OT_locate_missing,
    LINKFLOW_OT_auto_search_folder,
    LINKFLOW_OT_repair_references,
    LINKFLOW_OT_repair_broken_paths,
    LINKFLOW_OT_repair_duplicates,
    LINKFLOW_OT_validate_files,
    LINKFLOW_OT_verify_linked,
    # Report
    LINKFLOW_OT_report_library,
    LINKFLOW_OT_report_health,
    LINKFLOW_OT_report_missing,
    LINKFLOW_OT_report_overrides,
    LINKFLOW_OT_report_dependency,
    LINKFLOW_OT_report_summary,
    LINKFLOW_OT_export_csv,
    LINKFLOW_OT_export_text,
    # Batch
    LINKFLOW_OT_batch_remove_unused,
    LINKFLOW_OT_batch_open,
    LINKFLOW_OT_batch_refresh,
    LINKFLOW_OT_batch_diagnostics,
    LINKFLOW_OT_batch_validate,
    # Health
    LINKFLOW_OT_health_check,
    LINKFLOW_OT_one_click_health,
    # Analysis
    LINKFLOW_OT_scene_analysis,
    # Search
    LINKFLOW_OT_smart_search,
    # Refresh
    LINKFLOW_OT_refresh_list,
    LINKFLOW_OT_edit_active,
    LINKFLOW_OT_edit_selected,
    # Sort/Filter
    LINKFLOW_OT_set_sort,
    LINKFLOW_OT_set_filter_status,
    LINKFLOW_OT_set_filter_path,
    LINKFLOW_OT_set_filter_type,
    LINKFLOW_OT_set_dashboard_mode,
)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.VIEW3D_MT_object_context_menu.append(linkflow_context_menu)


def unregister():
    bpy.types.VIEW3D_MT_object_context_menu.remove(linkflow_context_menu)
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
