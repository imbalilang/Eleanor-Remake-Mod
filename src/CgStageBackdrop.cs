using System;
using System.Collections.Generic;
using TMPro;
using UnityEngine;
using UnityEngine.UI;

namespace EleanorRomance
{
    /// <summary>
    /// Full-screen CG stage backdrop rendered directly behind native DialogUIManager
    /// speech bubbles, choice buttons, and NarrationBox. Allows intimate CG chapters
    /// to run native typewriter dialogue, choices, and mid-scene CG swaps on top of
    /// full-screen CG artwork without building a separate Galgame UI system.
    /// </summary>
    internal static class CgStageBackdrop
    {
        private const string BackdropObjectName = "er_cg_stage_backdrop";
        private const string ToggleObjectName = "er_cg_stage_ui_toggle";
        private const int StageSortOrder = 29000;
        private static Canvas dialogCanvas;
        private static int previousSortOrder;
        private static GameObject backdropRoot;
        private static GameObject toggleRoot;
        private static Image cgImage;
        private static TextMeshProUGUI toggleLabel;
        private static bool bubblesHidden;

        internal static bool Active { get; private set; }
        internal static string CurrentCgKey { get; private set; }
        internal static bool BubblesHidden => bubblesHidden;
        internal static readonly List<string> ShownCgHistory = new List<string>();

        internal static void ResetHistory() => ShownCgHistory.Clear();

        internal static bool Show(string cgKey, DialogUIManager ui = null)
        {
            Hide();
            if (string.IsNullOrEmpty(cgKey)) return false;

            Active = true;
            CurrentCgKey = cgKey;
            ShownCgHistory.Add(cgKey);
            bubblesHidden = false;

            DialogUIManager dialogUi = ui ?? DialogUIManager.Instance;
            if (ReferenceEquals(dialogUi, null) || ReferenceEquals(dialogUi.clientBubble, null) || dialogUi.clientBubble == null)
            {
                // Headless / offline test fixture without Unity UI scene objects.
                return true;
            }

            try
            {
                Sprite sprite = EndingPageUI.GetCgSprite(cgKey);
                // In the game's CanvasBack the native bubbles, names, choices and the
                // narration clone are siblings. Use their actual canvas and raycaster.
                // A separate overlay canvas can cover nested canvases even with a lower
                // order, especially when letterboxing changes the UI camera.
                Transform host = dialogUi.clientBubble.transform.parent;
                Canvas canvas = host == null ? null : host.GetComponent<Canvas>();
                var raycaster = host == null ? null : host.GetComponent<GraphicRaycaster>();
                if (canvas == null || !canvas.isActiveAndEnabled || !canvas.isRootCanvas
                    || raycaster == null || !raycaster.isActiveAndEnabled)
                    throw new InvalidOperationException("Native dialogue canvas unavailable");
                previousSortOrder = canvas.sortingOrder;
                dialogCanvas = canvas;
                canvas.sortingOrder = StageSortOrder;
                backdropRoot = CreateLayer(BackdropObjectName, host);
                backdropRoot.transform.SetAsFirstSibling();
                Image bg = CreateImage(backdropRoot.transform, "bg", new Color(0.015f, 0.018f, 0.025f, 1f));
                Stretch(bg.rectTransform);
                bg.raycastTarget = true;

                // Full-screen click surface behind native bubbles:
                // restores bubbles if hidden, otherwise advances native dialogue.
                Button clickAdvance = bg.gameObject.AddComponent<Button>();
                clickAdvance.transition = Selectable.Transition.None;
                clickAdvance.onClick.AddListener(OnBackdropClicked);

                cgImage = CreateImage(backdropRoot.transform, "cg", sprite != null ? Color.white : new Color(0f, 0f, 0f, 0f));
                cgImage.raycastTarget = false;
                cgImage.preserveAspect = true;
                Stretch(cgImage.rectTransform);
                AspectRatioFitter fit = cgImage.gameObject.AddComponent<AspectRatioFitter>();
                fit.aspectRatio = 16f / 9f;
                fit.aspectMode = AspectRatioFitter.AspectMode.FitInParent;
                if (sprite != null)
                {
                    cgImage.sprite = sprite;
                    EndingPageUI.TrackCg(cgImage, cgKey);
                }

                BuildHideToggle(host);
                return true;
            }
            catch (Exception ex)
            {
                ModEntry.LogError("CgStageBackdrop.Show failed: " + ex);
                Hide();
                return false;
            }
        }

        internal static bool SwapCg(string cgKey)
        {
            if (!Active || string.IsNullOrEmpty(cgKey)) return false;
            CurrentCgKey = cgKey;
            ShownCgHistory.Add(cgKey);

            if (ReferenceEquals(cgImage, null) || cgImage == null)
            {
                // Headless test fixture.
                return true;
            }

            try
            {
                Sprite sprite = EndingPageUI.GetCgSprite(cgKey);
                if (sprite == null)
                {
                    ModEntry.Log("CgStageBackdrop.SwapCg: sprite not found for " + cgKey + ", keeping previous frame.");
                    return false;
                }
                cgImage.sprite = sprite;
                cgImage.color = Color.white;
                EndingPageUI.TrackCg(cgImage, cgKey);
                return true;
            }
            catch (Exception ex)
            {
                ModEntry.LogError("CgStageBackdrop.SwapCg failed: " + ex);
                return false;
            }
        }

        internal static void Hide()
        {
            Active = false;
            CurrentCgKey = null;
            bubblesHidden = false;
            cgImage = null;
            toggleLabel = null;
            RemoveLayer(ref toggleRoot);
            RemoveLayer(ref backdropRoot);
            if (!ReferenceEquals(dialogCanvas, null) && dialogCanvas != null
                && dialogCanvas.sortingOrder == StageSortOrder)
                dialogCanvas.sortingOrder = previousSortOrder;
            dialogCanvas = null;
        }

        private static void RemoveLayer(ref GameObject layer)
        {
            if (!ReferenceEquals(layer, null) && layer != null)
            {
                // Destroy is deferred. Stop blocking clicks in the same frame.
                layer.SetActive(false);
                UnityEngine.Object.Destroy(layer);
            }
            layer = null;
        }

        private static void OnBackdropClicked()
        {
            if (!Active || RestoreIfHidden()) return;
            var ui = DialogUIManager.Instance;
            if (ReferenceEquals(ui, null)) return;
            if (ui.currentDialog != null && ui.currentDialog.choices != null && ui.currentDialog.choices.Count > 0)
                return;
            try
            {
                if (TutorialUIManager.Instance != null)
                    TutorialUIManager.Instance.DismissAdvanceDialogHint();
                ui.OnAdvancePressed();
            }
            catch (Exception ex) { ModEntry.LogError("CgStageBackdrop advance failed: " + ex); }
        }

        internal static bool RestoreIfHidden()
        {
            if (!Active || !bubblesHidden) return false;
            SetBubblesHidden(false);
            return true;
        }

        private static void SetBubblesHidden(bool hidden)
        {
            bubblesHidden = hidden;
            if (ReferenceEquals(backdropRoot, null) || backdropRoot == null) return;
            // Cover the native UI only on explicit request. Do not write alpha or
            // interactability on pooled bubbles, including newly cloned narration.
            if (hidden)
            {
                backdropRoot.transform.SetAsLastSibling();
                toggleRoot.transform.SetAsLastSibling();
            }
            else backdropRoot.transform.SetAsFirstSibling();
            if (toggleLabel != null)
                toggleLabel.text = hidden ? "显示对白" : "隐藏对白";
        }

        private static void BuildHideToggle(Transform host)
        {
            toggleRoot = CreateLayer(ToggleObjectName, host);
            GameObject frame = new GameObject("frame", typeof(RectTransform));
            frame.transform.SetParent(toggleRoot.transform, false);
            Stretch(frame.GetComponent<RectTransform>());
            AspectRatioFitter fit = frame.AddComponent<AspectRatioFitter>();
            fit.aspectRatio = 16f / 9f;
            fit.aspectMode = AspectRatioFitter.AspectMode.FitInParent;

            Image plate = CreateImage(frame.transform, "hide_btn", new Color(0.06f, 0.05f, 0.09f, 0.72f));
            RectTransform rt = plate.rectTransform;
            rt.anchorMin = rt.anchorMax = rt.pivot = new Vector2(1f, 1f);
            rt.anchoredPosition = new Vector2(-28f, -24f);
            rt.sizeDelta = new Vector2(138f, 44f);
            Button btn = plate.gameObject.AddComponent<Button>();
            btn.onClick.AddListener(() => SetBubblesHidden(!bubblesHidden));

            GameObject txtObj = new GameObject("label", typeof(RectTransform), typeof(TextMeshProUGUI));
            txtObj.transform.SetParent(plate.transform, false);
            toggleLabel = txtObj.GetComponent<TextMeshProUGUI>();
            toggleLabel.text = "隐藏对白";
            TMP_FontAsset font = EndingPageUI.ResolvePageFont();
            if (font != null) toggleLabel.font = font;
            toggleLabel.fontSize = 20f;
            toggleLabel.alignment = TextAlignmentOptions.Center;
            toggleLabel.color = new Color(0.92f, 0.88f, 0.80f, 0.95f);
            toggleLabel.raycastTarget = false;
            Stretch(toggleLabel.rectTransform);

            // Keep the caption page's Continue button on screen through the CG dialogue,
            // in the same place and style; it advances the same native dialogue.
            Button continueButton = EndingPageUI.BuildStoryContinue(frame.transform, font);
            continueButton.onClick.AddListener(OnBackdropClicked);
        }

        private static GameObject CreateLayer(string name, Transform host)
        {
            GameObject layer = new GameObject(name, typeof(RectTransform));
            layer.transform.SetParent(host, false);
            Stretch(layer.GetComponent<RectTransform>());
            return layer;
        }

        private static Image CreateImage(Transform parent, string name, Color color)
        {
            GameObject go = new GameObject(name, typeof(RectTransform), typeof(Image));
            go.transform.SetParent(parent, false);
            Image img = go.GetComponent<Image>();
            img.color = color;
            return img;
        }

        private static void Stretch(RectTransform rt)
        {
            rt.anchorMin = Vector2.zero;
            rt.anchorMax = Vector2.one;
            rt.offsetMin = Vector2.zero;
            rt.offsetMax = Vector2.zero;
        }
    }
}
