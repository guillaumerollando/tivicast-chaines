# tivicast-chaines

Listes de chaînes de télé **gratuites**, une par pays, refaites chaque nuit pour [Tivicast](https://github.com/guillaumerollando/universal-tv-cast)
et tout lecteur qui lit le format M3U :

`https://guillaumerollando.github.io/tivicast-chaines/countries/fr.m3u` (remplacer `fr` par le code du pays ; `uk` pour le Royaume-Uni)

## Ce que fait le script

`construire.py` mélange des annuaires publics sous licence libre, puis retire les doublons, les chaînes payantes connues
(`payantes.txt`), celles interdites dans l'Union européenne (`interdites.txt`) et les serveurs qui rediffusent des chaînes
payantes. Les chaînes gratuites connues (`gratuites.txt`) sont gardées. Le tri n'est pas parfait : quelques chaînes peuvent
passer au travers. Rien n'est vérifié à la main chaque nuit, et une chaîne peut ne pas répondre ou être réservée à son pays.

Aucune vidéo n'est hébergée ici, seulement des adresses déjà publiques.

**Retirer une chaîne** : ouvrir une [demande](https://github.com/guillaumerollando/tivicast-chaines/issues) en donnant son nom et son pays.

## Sources

- [iptv-org/iptv](https://github.com/iptv-org/iptv) (domaine public)
- [TDTChannels](https://github.com/LaQuay/TDTChannels) (Apache 2.0), Espagne
- [M3UPT](https://github.com/LITUATUI/M3UPT) (MIT), Portugal

Le script est sous licence GPL-3.0.

## In English

Free-to-air TV channel lists, one per country, rebuilt every night from open directories, without duplicates, known pay
channels or servers that restream them. No video is hosted here. To have a channel removed, open an issue.
