import bpy
import os
import csv
import io
import platform


USER_NAME = platform.node() or "Artist"

# ---------------------------------------------------------------------------
# Library scanning
# ---------------------------------------------------------------------------

def get_library_status(lib):
    abs_path = bpy.path.abspath(lib.filepath)
    if not os.path.exists(abs_path):
        return 'MISSING'
    if has_broken_references(lib):
        return 'BROKEN'
    return 'HEALTHY'


def has_broken_references(lib):
    for obj in bpy.data.objects:
        if obj.library == lib:
            if obj.data is None and obj.type != 'EMPTY':
                return True
    for coll in bpy.data.collections:
        if coll.library == lib:
            if coll.override_library and coll.override_library.reference:
                ref_lib = coll.override_library.reference.library
                if ref_lib != lib:
                    return True
    return False


def get_library_objects(lib):
    return [o for o in bpy.data.objects if o.library == lib]


def get_library_collections(lib):
    return [c for c in bpy.data.collections if c.library == lib]


def get_library_overrides(lib):
    result = []
    for obj in bpy.data.objects:
        if obj.override_library and obj.override_library.reference:
            ref_lib = obj.override_library.reference.library
            if ref_lib == lib:
                result.append(obj)
    for coll in bpy.data.collections:
        if coll.override_library and coll.override_library.reference:
            ref_lib = coll.override_library.reference.library
            if ref_lib == lib:
                result.append(coll)
    return result


def get_library_users(lib):
    users = set()
    for obj in bpy.data.objects:
        if obj.library == lib or (obj.override_library and obj.override_library.reference and obj.override_library.reference.library == lib):
            users.add(obj.name)
        if obj.instance_collection and obj.instance_collection.library == lib:
            users.add(obj.name)
    for coll in bpy.data.collections:
        if coll.library == lib or (coll.override_library and coll.override_library.reference and coll.override_library.reference.library == lib):
            users.add(coll.name)
    return list(users)


def get_scene_statistics():
    stats = {
        'total_libraries': len(bpy.data.libraries),
        'total_objects': len(bpy.data.objects),
        'total_collections': len(bpy.data.collections),
        'total_overrides': 0,
        'total_instances': 0,
        'missing_libraries': 0,
        'absolute_paths': 0,
        'healthy': 0,
        'missing': 0,
        'broken': 0,
        'linked_objects': 0,
        'linked_collections': 0,
        'unused_libraries': [],
        'duplicates': {},
        'library_details': [],
    }

    path_count = {}
    used_libs = set()

    for obj in bpy.data.objects:
        lib = None
        if obj.instance_collection and obj.instance_collection.library:
            lib = obj.instance_collection.library
            stats['total_instances'] += 1
        elif obj.library:
            lib = obj.library
            stats['linked_objects'] += 1
        elif obj.override_library:
            if obj.override_library.reference and obj.override_library.reference.library:
                lib = obj.override_library.reference.library
                stats['total_overrides'] += 1
        if lib:
            used_libs.add(lib.name)

    for coll in bpy.data.collections:
        if coll.library:
            used_libs.add(coll.library.name)
            stats['linked_collections'] += 1
        if coll.override_library and coll.override_library.reference:
            stats['total_overrides'] += 1

    for lib in bpy.data.libraries:
        abs_path = bpy.path.abspath(lib.filepath)
        exists = os.path.exists(abs_path)
        broken = has_broken_references(lib)

        detail = {
            'name': lib.name,
            'filepath': lib.filepath,
            'abs_path': abs_path,
            'exists': exists,
            'is_absolute': os.path.isabs(lib.filepath),
            'owner': lib.get("linkflow_owner", ""),
            'is_favorite': lib.get("linkflow_favorite", False),
            'is_pinned': lib.get("linkflow_pinned", False),
        }

        if not exists:
            stats['missing'] += 1
            detail['status'] = 'MISSING'
        elif broken:
            stats['broken'] += 1
            detail['status'] = 'BROKEN'
        else:
            stats['healthy'] += 1
            detail['status'] = 'HEALTHY'

        if os.path.isabs(lib.filepath):
            stats['absolute_paths'] += 1

        path_count.setdefault(abs_path, []).append(lib.name)
        stats['library_details'].append(detail)

    for path, names in path_count.items():
        if len(names) > 1:
            stats['duplicates'][path] = names

    for lib in bpy.data.libraries:
        if lib.name not in used_libs:
            stats['unused_libraries'].append(lib.name)

    stats['missing_libraries'] = stats['missing']
    return stats


def get_library_stats(lib):
    objects = get_library_objects(lib)
    collections = get_library_collections(lib)
    overrides = get_library_overrides(lib)
    users = get_library_users(lib)

    broken_overrides = [o for o in overrides if isinstance(o, bpy.types.Object) and o.data is None]

    return {
        'objects': len(objects),
        'collections': len(collections),
        'overrides': len(overrides),
        'users': len(users),
        'broken_overrides': len(broken_overrides),
    }


def get_dependency_info(lib):
    info = {
        'objects': [],
        'collections': [],
        'instances': [],
        'overrides': [],
        'parent_libraries': [],
        'child_libraries': [],
    }

    for obj in bpy.data.objects:
        if obj.library == lib:
            info['objects'].append(obj.name)
        if obj.instance_collection and obj.instance_collection.library == lib:
            info['instances'].append(obj.name)
        if obj.override_library and obj.override_library.reference and obj.override_library.reference.library == lib:
            info['overrides'].append(obj.name)

    for coll in bpy.data.collections:
        if coll.library == lib:
            info['collections'].append(coll.name)
        if coll.override_library and coll.override_library.reference and coll.override_library.reference.library == lib:
            info['overrides'].append(coll.name)

    return info


# ---------------------------------------------------------------------------
# Path utilities
# ---------------------------------------------------------------------------

def is_relative(path):
    return not os.path.isabs(path)


def convert_to_relative(path):
    if os.path.isabs(path):
        return bpy.path.relpath(path)
    return path


def convert_to_absolute(path):
    return bpy.path.abspath(path)


def validate_path(path):
    abs_path = bpy.path.abspath(path)
    return os.path.exists(abs_path)


def get_library_file_size(lib):
    abs_path = bpy.path.abspath(lib.filepath)
    if os.path.exists(abs_path):
        try:
            return os.path.getsize(abs_path)
        except (OSError, PermissionError):
            return -1
    return -1


def format_file_size(size):
    if size < 0:
        return "Unknown"
    for unit in ('B', 'KB', 'MB', 'GB'):
        if size < 1024:
            return f"{size:.1f} {unit}"
        size /= 1024
    return f"{size:.1f} TB"


# ---------------------------------------------------------------------------
# Clipboard
# ---------------------------------------------------------------------------

def copy_to_clipboard(text):
    bpy.context.window_manager.clipboard = text
    return True


# ---------------------------------------------------------------------------
# Recent libraries tracking
# ---------------------------------------------------------------------------

_recent_libraries = []


def get_recent_libraries():
    return [name for name in _recent_libraries if name in bpy.data.libraries]


def add_to_recent(lib_name):
    from . import preferences
    prefs = bpy.context.preferences.addons[__package__].preferences
    max_recent = prefs.max_recent_libraries

    recent = get_recent_libraries()
    if lib_name in recent:
        recent.remove(lib_name)
    recent.insert(0, lib_name)
    global _recent_libraries
    _recent_libraries = recent[:max_recent]


# ---------------------------------------------------------------------------
# Report generation
# ---------------------------------------------------------------------------

def generate_library_report():
    stats = get_scene_statistics()
    text = f"{'='*60}\n  LINKFLOW - LIBRARY REPORT\n{'='*60}\n\n"
    text += f"Total Libraries: {stats['total_libraries']}\n"
    text += f"  Healthy: {stats['healthy']}\n"
    text += f"  Missing: {stats['missing']}\n"
    text += f"  Broken:  {stats['broken']}\n"
    text += f"Absolute Paths: {stats['absolute_paths']}\n\n"
    text += f"{'─'*60}\n  LIBRARY DETAILS\n{'─'*60}\n\n"
    for d in stats['library_details']:
        text += f"  [{d['status']:7s}] {d['name']}\n"
        text += f"          Path: {d['filepath']}\n"
        text += f"          Abs:  {d['abs_path']}\n"
        text += f"          Owner: {d.get('owner', 'None')}\n\n"
    return text


def generate_health_report():
    stats = get_scene_statistics()
    text = f"{'='*60}\n  LINKFLOW - HEALTH REPORT\n{'='*60}\n\n"
    text += f"  Overall Health: "
    if stats['missing'] == 0 and stats['broken'] == 0:
        text += "ALL GOOD\n"
    else:
        text += f"{stats['missing']} missing, {stats['broken']} broken\n"

    text += f"\n  Libraries: {stats['total_libraries']}\n"
    text += f"  Linked Objects: {stats['linked_objects']}\n"
    text += f"  Linked Collections: {stats['linked_collections']}\n"
    text += f"  Overrides: {stats['total_overrides']}\n"
    text += f"  Instances: {stats['total_instances']}\n\n"

    if stats['duplicates']:
        text += f"  DUPLICATE PATHS:\n"
        for path, names in stats['duplicates'].items():
            text += f"    {path}: {', '.join(names)}\n"
        text += "\n"

    if stats['unused_libraries']:
        text += f"  UNUSED LIBRARIES:\n"
        for name in stats['unused_libraries']:
            text += f"    {name}\n"

    return text


def generate_missing_report():
    stats = get_scene_statistics()
    text = f"{'='*60}\n  LINKFLOW - MISSING FILE REPORT\n{'='*60}\n\n"
    missing = [d for d in stats['library_details'] if not d['exists']]
    if not missing:
        text += "  No missing libraries found.\n"
    else:
        text += f"  Found {len(missing)} missing libraries:\n\n"
        for d in missing:
            text += f"  [{d['status']:7s}] {d['name']}\n"
            text += f"          Expected: {d['abs_path']}\n\n"
    return text


def generate_override_report():
    text = f"{'='*60}\n  LINKFLOW - OVERRIDE REPORT\n{'='*60}\n\n"
    total_overrides = 0
    broken = 0
    for obj in bpy.data.objects:
        if obj.override_library:
            total_overrides += 1
            if obj.data is None and obj.type != 'EMPTY':
                broken += 1
                text += f"  BROKEN: {obj.name} (type: {obj.type})\n"
    for coll in bpy.data.collections:
        if coll.override_library:
            total_overrides += 1
    text += f"\n  Total Overrides: {total_overrides}\n"
    text += f"  Broken Overrides: {broken}\n"
    if not broken:
        text += "  All overrides intact.\n"
    return text


def generate_dependency_report():
    text = f"{'='*60}\n  LINKFLOW - DEPENDENCY REPORT\n{'='*60}\n\n"
    for lib in bpy.data.libraries:
        deps = get_dependency_info(lib)
        text += f"  Library: {lib.name}\n"
        text += f"    Objects: {len(deps['objects'])}\n"
        text += f"    Collections: {len(deps['collections'])}\n"
        text += f"    Instances: {len(deps['instances'])}\n"
        text += f"    Overrides: {len(deps['overrides'])}\n\n"
    return text


def generate_project_summary():
    stats = get_scene_statistics()
    text = f"{'='*60}\n  LINKFLOW - PROJECT SUMMARY\n{'='*60}\n\n"
    text += f"  File: {bpy.data.filepath or 'Unsaved'}\n\n"
    text += f"  Libraries:          {stats['total_libraries']}\n"
    text += f"  Linked Objects:     {stats['linked_objects']}\n"
    text += f"  Linked Collections: {stats['linked_collections']}\n"
    text += f"  Overrides:          {stats['total_overrides']}\n"
    text += f"  Instances:          {stats['total_instances']}\n"
    text += f"  Missing:            {stats['missing']}\n"
    text += f"  Broken:             {stats['broken']}\n"
    text += f"  Absolute Paths:     {stats['absolute_paths']}\n"
    text += f"  Unused Libraries:   {len(stats['unused_libraries'])}\n"
    text += f"  Duplicate Paths:    {len(stats['duplicates'])}\n\n"

    if stats['total_libraries'] > 0:
        usage = ((stats['linked_objects'] + stats['linked_collections']) / max(1, stats['total_libraries']))
        text += f"  Avg Assets per Library: {usage:.1f}\n"

    return text


def generate_csv_report(report_type):
    stats = get_scene_statistics()
    output = io.StringIO()
    writer = csv.writer(output)

    if report_type == 'LIBRARY':
        writer.writerow(["Name", "Status", "Path", "Abs Path", "Absolute", "Exists", "Owner"])
        for d in stats['library_details']:
            writer.writerow([d['name'], d['status'], d['filepath'], d['abs_path'], d['is_absolute'], d['exists'], d.get('owner', '')])
    elif report_type == 'HEALTH':
        writer.writerow(["Metric", "Value"])
        writer.writerow(["Total Libraries", stats['total_libraries']])
        writer.writerow(["Healthy", stats['healthy']])
        writer.writerow(["Missing", stats['missing']])
        writer.writerow(["Broken", stats['broken']])
        writer.writerow(["Absolute Paths", stats['absolute_paths']])
        writer.writerow(["Linked Objects", stats['linked_objects']])
        writer.writerow(["Overrides", stats['total_overrides']])
        writer.writerow(["Unused Libraries", len(stats['unused_libraries'])])
    elif report_type == 'OVERRIDE':
        writer.writerow(["Type", "Name", "Library", "Status"])
        for obj in bpy.data.objects:
            if obj.override_library:
                status = "BROKEN" if (obj.data is None and obj.type != 'EMPTY') else "OK"
                lib_name = obj.override_library.reference.library.name if obj.override_library.reference and obj.override_library.reference.library else "N/A"
                writer.writerow(["OBJECT", obj.name, lib_name, status])
        for coll in bpy.data.collections:
            if coll.override_library:
                lib_name = coll.override_library.reference.library.name if coll.override_library.reference and coll.override_library.reference.library else "N/A"
                writer.writerow(["COLLECTION", coll.name, lib_name, "OK"])
    elif report_type == 'DEPENDENCY':
        writer.writerow(["Library", "Object", "Collection", "Instance", "Override"])
        for lib in bpy.data.libraries:
            deps = get_dependency_info(lib)
            writer.writerow([lib.name, len(deps['objects']), len(deps['collections']), len(deps['instances']), len(deps['overrides'])])

    return output.getvalue()


# ---------------------------------------------------------------------------
# Smart search
# ---------------------------------------------------------------------------

def smart_search(query):
    query = query.lower().strip()
    if not query:
        return list(bpy.data.libraries)

    results = []
    libs_by_name = {}
    libs_by_path = {}
    libs_by_object = {}
    libs_by_collection = {}

    for lib in bpy.data.libraries:
        if query in lib.name.lower():
            libs_by_name[lib.name] = lib
        if query in lib.filepath.lower():
            libs_by_path[lib.name] = lib
        abs_path = bpy.path.abspath(lib.filepath).lower()
        if query in abs_path:
            libs_by_path[lib.name] = lib

    for obj in bpy.data.objects:
        if query in obj.name.lower():
            if obj.library:
                libs_by_object[obj.library.name] = obj.library
            if obj.instance_collection and obj.instance_collection.library:
                libs_by_object[obj.instance_collection.library.name] = obj.instance_collection.library
            if obj.override_library and obj.override_library.reference and obj.override_library.reference.library:
                libs_by_object[obj.override_library.reference.library.name] = obj.override_library.reference.library

    for coll in bpy.data.collections:
        if query in coll.name.lower():
            if coll.library:
                libs_by_collection[coll.library.name] = coll.library

    seen = set()
    for d in [libs_by_name, libs_by_path, libs_by_object, libs_by_collection]:
        for name, lib in d.items():
            if name not in seen:
                results.append(lib)
                seen.add(name)

    return results


# ---------------------------------------------------------------------------
# Health / integrity checks
# ---------------------------------------------------------------------------

def get_project_health_score():
    stats = get_scene_statistics()
    score = 100
    if stats['missing'] > 0:
        score -= stats['missing'] * 10
    if stats['broken'] > 0:
        score -= stats['broken'] * 15
    if stats['absolute_paths'] > 0:
        score -= stats['absolute_paths'] * 2
    if stats['duplicates']:
        score -= len(stats['duplicates']) * 5
    if stats['unused_libraries']:
        score -= len(stats['unused_libraries']) * 3
    return max(0, score)


def find_broken_overrides():
    broken = []
    for obj in bpy.data.objects:
        if obj.override_library and obj.data is None and obj.type != 'EMPTY':
            broken.append(obj)
    return broken


def find_missing_collections():
    missing = []
    for coll in bpy.data.collections:
        if coll.library:
            abs_path = bpy.path.abspath(coll.library.filepath)
            if not os.path.exists(abs_path):
                missing.append(coll)
    return missing


def find_missing_objects():
    missing = []
    for obj in bpy.data.objects:
        if obj.library:
            abs_path = bpy.path.abspath(obj.library.filepath)
            if not os.path.exists(abs_path):
                missing.append(obj)
    return missing


classes = ()


def register():
    pass


def unregister():
    pass
