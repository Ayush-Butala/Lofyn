from backend.folder_processor import normalize_relative_path


def build_project_structure(relative_paths):

    tree = {}

    for relative_path in sorted(set(relative_paths)):

        normalized_path = normalize_relative_path(
            relative_path
        )

        parts = normalized_path.split("/")

        current = tree

        for part in parts[:-1]:

            if part not in current:
                current[part] = {}

            if not isinstance(current[part], dict):
                raise ValueError(
                    f"Conflicting file and folder path: {part}"
                )

            current = current[part]

        filename = parts[-1]

        if filename in current and isinstance(
            current[filename], dict
        ):
            raise ValueError(
                f"Conflicting file and folder path: {filename}"
            )

        current[filename] = None

    return tree


def format_project_structure(tree):

    lines = []

    def walk(node, prefix=""):

        items = sorted(
            node.items(),
            key=lambda item: (
                item[1] is None,
                item[0].lower()
            )
        )

        for index, (name, children) in enumerate(items):

            is_last = index == len(items) - 1

            connector = "└── " if is_last else "├── "

            is_directory = isinstance(children, dict)

            display_name = (
                f"{name}/" if is_directory else name
            )

            lines.append(
                prefix + connector + display_name
            )

            if is_directory:

                next_prefix = prefix + (
                    "    " if is_last else "│   "
                )

                walk(children, next_prefix)

    walk(tree)

    return "\n".join(lines)


def generate_project_structure(relative_paths):

    tree = build_project_structure(relative_paths)

    return format_project_structure(tree)