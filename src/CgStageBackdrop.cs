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
        private const int BackdropSortOrder = 29000;
        private const int BubbleSortOrder = 29500;
        private const int ToggleSortOrder = 29600;

        private sealed class ElevatedRecord
        {
            internal GameObject Target;
            internal Canvas Canvas;
            internal bool AddedCanvas;
            internal bool PrevOverrideSorting;
            internal int PrevSortingOrder;
            internal int PrevSortingLayerId;
            internal GraphicRaycaster Raycaster;
            internal bool AddedRaycaster;
            internal CanvasGroup Group;
            internal bool AddedGroup;
            internal float PrevAlpha;
            internal bool PrevInteractable;
            internal bool PrevBlocksRaycasts;
        }

        private static GameObject backdropRoot;
        private static GameObject toggleRoot;
        private static Image cgImage;
        private static TextMeshProUGUI toggleLabel;
        private static Canvas cachedDialogCanvas;
        private static readonly List<ElevatedRecord> elevated = new List<ElevatedRecord>();
        private static readonly HashSet<GameObject> elevatedSet = new HashSet<GameObject>();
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
                Canvas dialogCanvas = dialogUi.clientBubble.GetComponentInParent<Canvas>();
                if (dialogCanvas != null) dialogCanvas = dialogCanvas.rootCanvas;
                cachedDialogCanvas = dialogCanvas;

                backdropRoot = BuildCanvasRoot(BackdropObjectName, dialogCanvas, BackdropSortOrder);
                Image bg = CreateImage(backdropRoot.transform, "bg", new Color(0.015f, 0.018f, 0.025f, 0.98f));
                Stretch(bg.rectTransform);
                bg.raycastTarget = true;

                // Full-screen click surface behind elevated bubbles:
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

                ElevateDialogObjects(dialogUi);
                BuildHideToggle(dialogCanvas);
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

        internal static void SyncElevations(DialogUIManager ui)
        {
            if (!Active || ReferenceEquals(ui, null)) return;
            try { ElevateDialogObjects(ui); }
            catch (Exception ex) { ModEntry.LogError("CgStageBackdrop.SyncElevations failed: " + ex); }
        }

        internal static void EnsureElevated(GameObject target)
        {
            if (!Active || ReferenceEquals(target, null) || target == null) return;
            if (elevatedSet.Contains(target)) return;
            try
            {
                Canvas existingCanvas = target.GetComponent<Canvas>();
                bool addedCanvas = existingCanvas == null;
                Canvas canvas = addedCanvas ? target.AddComponent<Canvas>() : existingCanvas;

                var rec = new ElevatedRecord
                {
                    Target = target,
                    Canvas = canvas,
                    AddedCanvas = addedCanvas,
                    PrevOverrideSorting = canvas.overrideSorting,
                    PrevSortingOrder = canvas.sortingOrder,
                    PrevSortingLayerId = canvas.sortingLayerID,
                };

                canvas.overrideSorting = true;
                if (cachedDialogCanvas != null) canvas.sortingLayerID = cachedDialogCanvas.sortingLayerID;
                canvas.sortingOrder = BubbleSortOrder;

                GraphicRaycaster existingRaycaster = target.GetComponent<GraphicRaycaster>();
                if (existingRaycaster == null)
                {
                    rec.Raycaster = target.AddComponent<GraphicRaycaster>();
                    rec.AddedRaycaster = true;
                }
                else
                {
                    rec.Raycaster = existingRaycaster;
                }

                CanvasGroup existingGroup = target.GetComponent<CanvasGroup>();
                bool addedGroup = existingGroup == null;
                CanvasGroup group = addedGroup ? target.AddComponent<CanvasGroup>() : existingGroup;
                rec.Group = group;
                rec.AddedGroup = addedGroup;
                rec.PrevAlpha = group.alpha;
                rec.PrevInteractable = group.interactable;
                rec.PrevBlocksRaycasts = group.blocksRaycasts;

                if (bubblesHidden)
                {
                    group.alpha = 0f;
                    group.interactable = false;
                    group.blocksRaycasts = false;
                }

                elevated.Add(rec);
                elevatedSet.Add(target);
            }
            catch (Exception ex)
            {
                ModEntry.LogError("CgStageBackdrop.EnsureElevated failed: " + ex);
            }
        }

        internal static void Hide()
        {
            Active = false;
            CurrentCgKey = null;
            bubblesHidden = false;
            RestoreElevated();
            cachedDialogCanvas = null;
            cgImage = null;
            toggleLabel = null;

            if (!ReferenceEquals(toggleRoot, null))
            {
                try { if (toggleRoot != null) UnityEngine.Object.Destroy(toggleRoot); }
                catch { }
                toggleRoot = null;
            }
            if (!ReferenceEquals(backdropRoot, null))
            {
                try { if (backdropRoot != null) UnityEngine.Object.Destroy(backdropRoot); }
                catch { }
                backdropRoot = null;
            }
        }

        private static void ElevateDialogObjects(DialogUIManager ui)
        {
            if (ui.clientBubble != null) EnsureElevated(ui.clientBubble.gameObject);
            if (ui.clientNameBubble != null) EnsureElevated(ui.clientNameBubble);
            if (ui.playerBubble != null) EnsureElevated(ui.playerBubble.gameObject);
            if (ui.secBubble != null) EnsureElevated(ui.secBubble.gameObject);
            if (ui.secNameBubble != null) EnsureElevated(ui.secNameBubble);
            if (ui.dialogChoiceBubbles != null)
            {
                for (int i = 0; i < ui.dialogChoiceBubbles.Count; i++)
                {
                    var cb = ui.dialogChoiceBubbles[i];
                    if (cb != null) EnsureElevated(cb.gameObject);
                }
            }
            GameObject narObj = NarrationBox.CurrentObject;
            if (narObj != null) EnsureElevated(narObj);
        }

        private static void RestoreElevated()
        {
            for (int i = elevated.Count - 1; i >= 0; i--)
            {
                var rec = elevated[i];
                try
                {
                    if (rec.Target == null) continue;
                    if (rec.Group != null)
                    {
                        if (rec.AddedGroup) UnityEngine.Object.Destroy(rec.Group);
                        else
                        {
                            rec.Group.alpha = rec.PrevAlpha;
                            rec.Group.interactable = rec.PrevInteractable;
                            rec.Group.blocksRaycasts = rec.PrevBlocksRaycasts;
                        }
                    }
                    if (rec.AddedRaycaster && rec.Raycaster != null)
                        UnityEngine.Object.Destroy(rec.Raycaster);
                    if (rec.Canvas != null)
                    {
                        if (rec.AddedCanvas) UnityEngine.Object.Destroy(rec.Canvas);
                        else
                        {
                            rec.Canvas.overrideSorting = rec.PrevOverrideSorting;
                            rec.Canvas.sortingLayerID = rec.PrevSortingLayerId;
                            rec.Canvas.sortingOrder = rec.PrevSortingOrder;
                        }
                    }
                }
                catch (Exception ex)
                {
                    ModEntry.LogError("CgStageBackdrop.RestoreElevated failed: " + ex);
                }
            }
            elevated.Clear();
            elevatedSet.Clear();
        }

        private static readonly System.Reflection.MethodInfo onBubbleClickedMethod =
            HarmonyLib.AccessTools.Method(typeof(DialogUIManager), "OnBubbleClicked");

        private static void OnBackdropClicked()
        {
            if (!Active) return;
            if (bubblesHidden)
            {
                SetBubblesHidden(false);
                return;
            }
            var ui = DialogUIManager.Instance;
            if (ReferenceEquals(ui, null)) return;
            if (ui.currentDialog != null && ui.currentDialog.choices != null && ui.currentDialog.choices.Count > 0)
                return;
            try
            {
                if (onBubbleClickedMethod != null) onBubbleClickedMethod.Invoke(ui, null);
                else ui.ContinueConversation();
            }
            catch (Exception ex) { ModEntry.LogError("CgStageBackdrop advance failed: " + ex); }
        }

        private static void SetBubblesHidden(bool hidden)
        {
            bubblesHidden = hidden;
            for (int i = 0; i < elevated.Count; i++)
            {
                var rec = elevated[i];
                if (rec.Group == null) continue;
                rec.Group.alpha = hidden ? 0f : rec.PrevAlpha;
                rec.Group.interactable = !hidden && rec.PrevInteractable;
                rec.Group.blocksRaycasts = !hidden && rec.PrevBlocksRaycasts;
            }
            if (toggleLabel != null)
                toggleLabel.text = hidden ? "显示对白" : "隐藏对白";
        }

        private static void BuildHideToggle(Canvas dialogCanvas)
        {
            toggleRoot = BuildCanvasRoot(ToggleObjectName, dialogCanvas, ToggleSortOrder);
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
        }

        private static GameObject BuildCanvasRoot(string name, Canvas matchCanvas, int sortOrder)
        {
            GameObject root = new GameObject(name,
                typeof(RectTransform), typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            UnityEngine.Object.DontDestroyOnLoad(root);
            Canvas c = root.GetComponent<Canvas>();
            if (matchCanvas != null && matchCanvas.renderMode != RenderMode.ScreenSpaceOverlay && matchCanvas.worldCamera != null)
            {
                c.renderMode = matchCanvas.renderMode;
                c.worldCamera = matchCanvas.worldCamera;
                c.planeDistance = matchCanvas.planeDistance;
                c.sortingLayerID = matchCanvas.sortingLayerID;
            }
            else
            {
                c.renderMode = RenderMode.ScreenSpaceOverlay;
            }
            c.sortingOrder = sortOrder;

            CanvasScaler scaler = root.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.Expand;
            return root;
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
