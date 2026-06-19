# Streak systém — zadání

## Cyklus
Měsíční. Streak začíná 1. dne v měsíci (nebo prvním dnem s aktivitou). Koncem měsíce se vždy uzavře a resetuje.

## Úrovně (milníky)
- 3 dny v řadě → bonus X sats
- 7 dní v řadě → bonus X sats
- 14 dní v řadě → bonus X sats
- 30 dní v řadě → bonus X sats
*(konkrétní hodnoty nastavitelné rodičem per dítě)*

## Multiplier
Podle průměrného počtu úkolů/den se bonus násobí (čím více úkolů průměrně, tím vyšší faktor).

## Počítání dní streaku
Streak se počítá podle `submitted_at` (kdy dítě úkol skutečně splnilo), ale pouze pro completions které rodič **nakonec schválil** (status approved/settled). Zpětné schválení tedy správně "odemkne" den kdy byl úkol skutečně splněn — dítě není penalizováno za pomalého rodiče, zároveň nemůže podvádět bez schválení.

## Přerušení streaku
- Den bez schváleného úkolu = přerušení
- Zaznamená se nejvyšší dokončená úroveň (např. 5 dní → zapíše se úroveň 3 dní)
- Streak se resetuje a ihned další den začíná nový (stále ve stejném měsíci)
- V jednom měsíci může být více resetů → splněné úrovně se kumulují

## Konec měsíce — lazy close
Měsíc se **neuzavírá automaticky** 1. dne nového měsíce, ale lazy způsobem:
- Při každém approvu rodič se zkontroluje zda `submitted_at` schvalovaného completion patří do aktuálního nebo předchozího měsíce
- Pokud patří do předchozího měsíce a ten ještě nebyl uzavřen → nejdřív se uzavře předchozí měsíc (zapíší se bonusy), pak teprve approval
- Tím se zachytí i opožděná schválení z předchozího měsíce
- Rodič musí schválit alespoň jeden úkol v novém měsíci aby se předchozí měsíc uzavřel
- Splněné úrovně uzavřeného měsíce se předají rodiči **ke schválení** (ne automaticky k výplatě)
- 1. nového měsíce začíná streak od nuly

## Výplata
- Rodič vidí v admin panelu nevyplacené streak bonusy (status `pending`)
- Rodič sám rozhodne zda a kdy je zahrne do výplaty
- Bonusy jsou zahrnuty do standardního settlement flow (spolu s odměnami za úkoly)
