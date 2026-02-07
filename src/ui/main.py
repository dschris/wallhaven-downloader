import flet as ft
from src.core.sync import SyncManager
from src.core.db import DB
from src.service.scheduler import SchedulerService
from src.config import DEFAULT_DOWNLOAD_PATH
import threading
import time
from pathlib import Path
import os
import logging

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

def main(page: ft.Page):
    page.title = "Wallhaven Downloader V3"
    page.window_resizable = True
    page.window_resizable = True
    # page.scroll = ft.ScrollMode.AUTO  <-- REMOVE THIS, causes conflict with expand


    # Initialize Services
    db = DB()
    api_key = db.get_setting("api_key", "")
    sync_manager = SyncManager(api_key)
    scheduler = SchedulerService()
    scheduler.start()
    
    # Load initial schedule
    saved_interval = int(db.get_setting("shuffle_interval", 15))
    saved_path = db.get_setting("sync_path", str(DEFAULT_DOWNLOAD_PATH))
    scheduler.schedule_rotation(saved_interval, saved_path)

    # --- State Variables ---
    current_tab = "dashboard"

    # --- UI Components ---

    def save_settings(e):
        db.set_setting("api_key", api_key_field.value)
        db.set_setting("sync_path", sync_path_field.value)
        db.set_setting("shuffle_interval", int(interval_slider.value))
        
        # Update running instances
        sync_manager.api.api_key = api_key_field.value
        scheduler.schedule_rotation(int(interval_slider.value), sync_path_field.value)
        
        page.snack_bar = ft.SnackBar(ft.Text("Settings Saved!"))
        page.icon = ft.Icons.CHECK
        page.snack_bar.open = True
        page.update()

    progress_bar = ft.ProgressBar(visible=False)
    status_text = ft.Text("", visible=False)

    def show_error(message):
        page.snack_bar = ft.SnackBar(ft.Text(message), bgcolor=ft.Colors.ERROR)
        page.snack_bar.open = True
        page.update()

    def update_status(message):
        status_text.value = message
        status_text.visible = True
        page.update()

    # Settings Tab
    api_key_field = ft.TextField(label="API Key", value=api_key, password=True, can_reveal_password=True)
    sync_path_field = ft.TextField(label="Default Download Path", value=str(DEFAULT_DOWNLOAD_PATH))
    
    interval_value_text = ft.Text(f"{saved_interval} minutes")
    def on_slider_change(e):
        interval_value_text.value = f"{int(e.control.value)} minutes"
        # Update scheduler immediately
        db.set_setting("shuffle_interval", int(e.control.value))
        scheduler.schedule_rotation(int(e.control.value), sync_path_field.value)
        page.update()

    interval_slider = ft.Slider(
        min=1, max=60, divisions=59, value=saved_interval, label="{value} min", on_change=on_slider_change
    )

    save_settings_btn = ft.ElevatedButton("Save Settings", on_click=save_settings)

    settings_view = ft.Column([
        ft.Text("Settings", size=30, weight=ft.FontWeight.BOLD),
        api_key_field,
        sync_path_field,
        save_settings_btn
    ], visible=False)

    # Dashboard Tab
    def force_rotate(e):
        def run_rotate():
            try:
                progress_bar.visible = True
                page.update()
                # Use current sync path from settings field
                path = sync_path_field.value if sync_path_field.value else str(DEFAULT_DOWNLOAD_PATH)
                scheduler.rotate_wallpaper(path)
                page.snack_bar = ft.SnackBar(ft.Text("Wallpaper Rotated!"))
                page.snack_bar.open = True
            except Exception as ex:
                show_error(f"Error: {ex}")
            finally:
                progress_bar.visible = False
                page.update()
        
        threading.Thread(target=run_rotate).start()

    force_rotate_btn = ft.ElevatedButton("Next Wallpaper", icon=ft.Icons.REFRESH, on_click=force_rotate)
    
    dashboard_view = ft.Column([
        ft.Text("Dashboard", size=30, weight=ft.FontWeight.BOLD),
        ft.Text(f"Current Collection Path: {DEFAULT_DOWNLOAD_PATH}"),
        ft.Divider(),
        ft.Text("Shuffle Interval"),
        ft.Row([interval_slider, interval_value_text]),
        ft.Divider(),
        force_rotate_btn
    ], visible=True)
    
    # Collections Tab
    collection_input = ft.TextField(label="Collection ID (e.g. 12345)")
    username_input = ft.TextField(label="Username")
    collection_name_input = ft.TextField(label="Collection Name")
    
    def add_collection_click(e):
        if collection_input.value and username_input.value:
            # use current path from settings + collection name as subdirectory
            root_path = sync_path_field.value if sync_path_field.value else str(DEFAULT_DOWNLOAD_PATH)
            label = collection_name_input.value if collection_name_input.value else f"{username_input.value}'s Collection"
            
            # Sanitize label for folder name
            safe_label = "".join(c for c in label if c.isalnum() or c in (' ', '-', '_')).strip()
            full_path = Path(root_path) / safe_label
            
            db.add_collection(collection_input.value, username_input.value, label, full_path)
            refresh_collections()
            collection_input.value = ""
            username_input.value = ""
            collection_name_input.value = ""
            page.update()

    collections_list = ft.Column(scroll=ft.ScrollMode.AUTO, expand=True)

    full_sync_switch = ft.Switch(label="Force Full Sync (Check all images)", value=False)

    def sync_click(e, col_id):
        logging.info(f"Sync clicked for collection ID: {col_id}")
        # Find collection details
        cols = db.get_collections()
        target = next((c for c in cols if str(c['id']) == str(col_id)), None)
        if target:
            logging.info(f"Found target collection: {target['label']}")
            # Run in thread to not block UI
            def run_sync():
                try:
                    logging.info("Starting sync thread...")
                    progress_bar.visible = True
                    update_status("Starting sync...")
                    page.update()
                    count = sync_manager.sync_collection(
                        target['username'], 
                        target['id'], 
                        target['label'], 
                        target['sync_path'],
                        progress_callback=update_status,
                        full_sync=full_sync_switch.value
                    )
                    page.snack_bar = ft.SnackBar(ft.Text(f"Sync Complete! {count} new images."))
                    page.snack_bar.open = True
                except Exception as ex:
                    logging.error(f"Sync Failed: {ex}")
                    show_error(f"Sync Failed: {ex}")
                finally:
                    progress_bar.visible = False
                    status_text.visible = False
                    page.update()
            
            threading.Thread(target=run_sync).start()


    def delete_collection_click(e, col_id):
        db.delete_collection(col_id)
        refresh_collections()

    def refresh_collections():
        cols = db.get_collections()
        collections_list.controls.clear()
        for col in cols:
            thumbnail_path = db.get_collection_thumbnail(col['id'])
            leading_control = ft.Image(src=thumbnail_path, width=50, height=50, fit=ft.ImageFit.COVER, border_radius=5) if thumbnail_path and os.path.exists(thumbnail_path) else ft.Icon(ft.Icons.IMAGE, size=40)

            collections_list.controls.append(
                ft.Card(
                    content=ft.Container(
                        content=ft.Column([
                            ft.ListTile(
                                leading=leading_control,
                                title=ft.Text(col['label']),
                                subtitle=ft.Text(f"ID: {col['id']} | Path: {col['sync_path']}"),
                            ),
                            ft.Row([
                                ft.TextButton("Sync Now", on_click=lambda e, cid=col['id']: sync_click(e, cid)),
                                ft.TextButton("Delete", on_click=lambda e, cid=col['id']: delete_collection_click(e, cid))
                            ], alignment=ft.MainAxisAlignment.END)
                        ]),
                        padding=10
                    )
                )
            )
        page.update()

    refresh_collections() # Initial load

    collections_view = ft.Column([
        ft.Text("Collections", size=30, weight=ft.FontWeight.BOLD),
        ft.Row([username_input, collection_input, collection_name_input], wrap=True), 
        ft.Row([
            ft.ElevatedButton("Add Collection", on_click=add_collection_click),
            full_sync_switch
        ], alignment=ft.MainAxisAlignment.SPACE_BETWEEN),
        collections_list
    ], visible=False, expand=True) # Removed scroll=ft.ScrollMode.AUTO


    # Navigation
    def change_tab(e):
        # Hide all views
        dashboard_view.visible = False
        collections_view.visible = False
        settings_view.visible = False

        index = e.control.selected_index
        if index == 0:
            dashboard_view.visible = True
        elif index == 1:
            collections_view.visible = True
        elif index == 2:
            settings_view.visible = True
        page.update()

    nav_rail = ft.NavigationRail(
        selected_index=0,
        label_type=ft.NavigationRailLabelType.ALL,
        min_width=100,
        min_extended_width=400,
        group_alignment=-0.9,
        destinations=[
            ft.NavigationRailDestination(
                icon=ft.Icons.DASHBOARD_OUTLINED, 
                selected_icon=ft.Icons.DASHBOARD, 
                label="Dashboard"
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.COLLECTIONS_OUTLINED, 
                selected_icon=ft.Icons.COLLECTIONS, 
                label="Collections"
            ),
            ft.NavigationRailDestination(
                icon=ft.Icons.SETTINGS_OUTLINED, 
                selected_icon=ft.Icons.SETTINGS, 
                label="Settings"
            ),
        ],
        on_change=change_tab,
    )

    page.add(
        ft.Row(
            [
                nav_rail,
                ft.VerticalDivider(width=1),
                ft.Column([dashboard_view, collections_view, settings_view], expand=True, alignment=ft.MainAxisAlignment.START)
            ],
            expand=True,
        ),
        ft.Column([status_text, progress_bar])
    )

if __name__ == "__main__":
    ft.app(target=main)
