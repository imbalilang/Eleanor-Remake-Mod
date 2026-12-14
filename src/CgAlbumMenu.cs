using System;
using HarmonyLib;
using UnityEngine;
using UnityEngine.UI;

namespace EleanorRomance
{
    [HarmonyPatch(typeof(EscapeUIManager), nameof(EscapeUIManager.OpenEscapeMenu))]
    internal static class AlbumMenuPatch
    {
        private static void Postfix(EscapeUIManager __instance)
        {
            if (!ModEntry.Enabled) return;
            try { EndingPageUI.AddAlbumButton(__instance.menuPanel); }
            catch (Exception ex) { ModEntry.LogError("Could not add the album button: " + ex.Message); }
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
        private static AlbumView album;
        internal static bool AlbumOpen => album != null && album.Visible;

        internal static void AddAlbumButton(GameObject menu)
        {
            RemoveAlbumMenu();
            if (menu == null || !menu.activeInHierarchy) return;

            // The native 300 x 330 menu is centered in the full-screen panel.
            // Stay outside its layout group and inherit the menu's visibility and lifetime.
            Image face = NewImage(menu.transform, "er_open_cg_album", AlbumView.Gold);
            albumButton = face.gameObject;
            RectTransform rect = face.rectTransform;
            rect.anchorMin = rect.anchorMax = new Vector2(0.5f, 0.5f);
            rect.sizeDelta = new Vector2(264, 48);
            rect.anchoredPosition = new Vector2(0, -203);

            AlbumView.Label(face.transform, L.Get("er_album_title"), ResolvePageFont(), 24, AlbumView.Ink);
            AlbumView.Click(face, () =>
            {
                if (PageOpen || menu == null || !menu.activeInHierarchy) return;
                album = new AlbumView();
                album.Open(menu.transform);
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
        }
    }
}
