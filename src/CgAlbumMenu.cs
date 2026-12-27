using System;
using HarmonyLib;
using TMPro;
using UnityEngine;
using UnityEngine.Localization.Components;
using UnityEngine.UI;

namespace EleanorRomance
{
    [HarmonyPatch(typeof(EscapeUIManager), nameof(EscapeUIManager.OpenEscapeMenu))]
    internal static class AlbumMenuPatch
    {
        private static void Postfix(EscapeUIManager __instance)
        {
            if (!ModEntry.Enabled) return;
            try { EndingPageUI.AddAlbumButton(__instance); }
            catch (Exception ex)
            {
                EndingPageUI.RemoveAlbumMenu();
                ModEntry.LogError("Could not add the album button: " + ex.Message);
            }
        }
    }

    [HarmonyPatch(typeof(EscapeUIManager), nameof(EscapeUIManager.CloseEscapeMenu))]
    internal static class AlbumMenuClosedPatch
    {
        private static void Postfix() => EndingPageUI.RemoveAlbumMenu();
    }

    [HarmonyPatch(typeof(StoreUIManager), nameof(StoreUIManager.ResolveEscape))]
    internal static class AlbumEscapePatch
    {
        // Native input can resolve the same key twice within one frame.
        private static int handledFrame = -1;
        private static bool Prefix(ref bool __result)
        {
            int frame = Time.frameCount;
            if (frame != handledFrame)
            {
                if (!EndingPageUI.AlbumOpen) return true;
                handledFrame = frame;
                EndingPageUI.BackFromAlbum();
            }
            __result = true;
            return false;
        }
    }

    public static partial class EndingPageUI
    {
        private static GameObject albumButton;
        private static RectTransform albumMenuList;
        private static float albumRowHeight;
        private static AlbumView album;
        internal static bool AlbumOpen => album != null && album.Visible;

        internal static void AddAlbumButton(EscapeUIManager manager)
        {
            RemoveAlbumMenu();
            GameObject menu = manager.menuPanel;
            if (menu == null || !menu.activeInHierarchy) return;

            // Clone the native row, including its sprite, transitions, font and layout.
            var template = menu.transform.Find("_EscapeMenu/ButtonOption") as RectTransform;
            if (template == null) throw new InvalidOperationException("Escape menu option row missing");
            var layout = template.parent.GetComponent<VerticalLayoutGroup>();
            if (layout == null) throw new InvalidOperationException("Escape menu layout missing");
            albumButton = UnityEngine.Object.Instantiate(template.gameObject, layout.transform, false);
            albumButton.name = "er_open_cg_album";
            albumButton.transform.SetSiblingIndex(template.GetSiblingIndex() + 1);

            // The prefab has a persistent OnOption listener and two native label writers.
            // RemoveAllListeners alone would leave the serialized settings action intact.
            var button = albumButton.GetComponent<Button>();
            button.onClick = new Button.ButtonClickedEvent();
            var label = albumButton.GetComponentInChildren<TextMeshProUGUI>(true);
            var localizer = label.GetComponent<TMPLocalizer>();
            if (localizer != null) localizer.enabled = false;
            var localized = label.GetComponent<LocalizeStringEvent>();
            if (localized != null) localized.enabled = false;
            label.fontSizeMax = label.fontSize;
            label.fontSizeMin = label.fontSize * 0.65f;
            label.enableAutoSizing = true;
            label.enableWordWrapping = false;
            label.text = L.Get("er_album_title");

            albumMenuList = (RectTransform)layout.transform;
            albumRowHeight = template.rect.height + layout.spacing;
            albumMenuList.sizeDelta += Vector2.up * albumRowHeight;
            button.onClick.AddListener(() =>
            {
                if (AlbumOpen || PageOpen || menu == null || !menu.activeInHierarchy) return;
                try
                {
                    manager.OnAnyClick();
                    album = new AlbumView();
                    album.Open(menu.transform);
                }
                catch (Exception ex)
                {
                    CloseAlbum();
                    ModEntry.LogError("CG album view failed: " + ex);
                }
            });
        }

        internal static void BackFromAlbum()
        {
            if (AlbumOpen && album.BackToGrid()) return;
            CloseAlbum();
        }

        private static void CloseAlbum()
        {
            album?.Close();
            album = null;
        }

        internal static void RemoveAlbumMenu()
        {
            CloseAlbum();
            if (!ReferenceEquals(albumButton, null) && albumButton != null)
            {
                albumButton.SetActive(false);
                UnityEngine.Object.Destroy(albumButton);
            }
            albumButton = null;
            if (!ReferenceEquals(albumMenuList, null) && albumMenuList != null)
                albumMenuList.sizeDelta -= Vector2.up * albumRowHeight;
            albumMenuList = null;
        }
    }
}
