using System.Windows;
using System.Windows.Controls;

namespace ConfigApp.Tabs
{
    public class MoreTab : Tab
    {
        private static Button GenerateInfoButton(string text, RoutedEventHandler eventHandler)
        {
            var button = new Button()
            {
                Content = text,
                Width = 75f,
                Height = 20f,
                HorizontalAlignment = HorizontalAlignment.Right,
                VerticalAlignment = VerticalAlignment.Center
            };
            button.Click += eventHandler;

            return button;
        }

        protected override void InitContent()
        {
            PushNewColumn(new GridLength(310f));
            PushNewColumn(new GridLength(85f));

            PushRowPair("Открыть страницу мода", GenerateInfoButton("GTA5-Mods", (sender, eventArgs) =>
            {
                Utils.OpenURL("https://www.gta5-mods.com/scripts/chaos-mod-v");
            }));
            PopRow();

            PushRowPair("Нравится мод? Поддержите автора :)", GenerateInfoButton("PayPal", (sender, eventArgs) =>
            {
                Utils.OpenURL("https://paypal.me/EmrCue");
            }));
            PopRow();

            PushRowPair("Хотите помочь разработке? Исходный код открыт!", GenerateInfoButton("GitHub", (sender, eventArgs) =>
            {
                Utils.OpenURL("https://github.com/gta-chaos-mod/ChaosModV");
            }));
            PopRow();

            PushRowPair("Присоединиться к Discord: новости, помощь и другое", GenerateInfoButton("Discord", (sender, eventArgs) =>
            {
                Utils.OpenURL("https://discord.gg/w2tDeKVaF9");
            }));
        }
    }
}
