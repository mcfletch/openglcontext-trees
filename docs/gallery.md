# Gallery

Every picture is a tree grown by `oglc-trees-grow` from the command line under it and drawn from the side, standing on grass, with a bar marking a round number of metres. `--set NAME=VALUE` sets a tree parameter by name; [parameters.md](parameters.md) says what each does, and the pictures are made again by `oglc-trees-gallery` from [gallery.json](gallery.json).

## The species

Each species preset grown to the age it is set for (the Seasons value of its preset), in summer, from seed 2. A season is about a year.

### Pine

![Pine](gallery/species-pine.jpg)

```bash
oglc-trees-grow --species pine --seed 2 --picture species-pine.jpg
```

### Spruce

![Spruce](gallery/species-spruce.jpg)

```bash
oglc-trees-grow --species spruce --seed 2 --picture species-spruce.jpg
```

### Redwood

![Redwood](gallery/species-redwood.jpg)

```bash
oglc-trees-grow --species redwood --seed 2 --picture species-redwood.jpg
```

### Oak

![Oak](gallery/species-oak.jpg)

```bash
oglc-trees-grow --species oak --seed 2 --picture species-oak.jpg
```

### Linden

![Linden](gallery/species-linden.jpg)

```bash
oglc-trees-grow --species linden --seed 2 --picture species-linden.jpg
```

### Acacia

![Acacia](gallery/species-acacia.jpg)

```bash
oglc-trees-grow --species acacia --seed 2 --picture species-acacia.jpg
```

### Birch

![Birch](gallery/species-birch.jpg)

```bash
oglc-trees-grow --species birch --seed 2 --picture species-birch.jpg
```

### Sugar maple

![Sugar maple](gallery/species-sugar-maple.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --picture species-sugar-maple.jpg
```

### Red maple

![Red maple](gallery/species-red-maple.jpg)

```bash
oglc-trees-grow --species 'red maple' --seed 2 --picture species-red-maple.jpg
```

### Silver maple

![Silver maple](gallery/species-silver-maple.jpg)

```bash
oglc-trees-grow --species 'silver maple' --seed 2 --picture species-silver-maple.jpg
```

### Bigleaf maple

![Bigleaf maple](gallery/species-bigleaf-maple.jpg)

```bash
oglc-trees-grow --species 'bigleaf maple' --seed 2 --picture species-bigleaf-maple.jpg
```

### Norway maple

![Norway maple](gallery/species-norway-maple.jpg)

```bash
oglc-trees-grow --species 'Norway maple' --seed 2 --picture species-norway-maple.jpg
```

### Japanese maple

![Japanese maple](gallery/species-japanese-maple.jpg)

```bash
oglc-trees-grow --species 'Japanese maple' --seed 2 --picture species-japanese-maple.jpg
```

## An oak growing up

One oak, seed 2, stopped at four ages. Its trunk is 0.9 m across at the base at 50 seasons and 1.8 m at 100.

### Oak at 30 seasons

![Oak at 30 seasons](gallery/oak-30.jpg)

```bash
oglc-trees-grow --species oak --seasons 30 --seed 2 --picture oak-30.jpg
```

### Oak at 50 seasons

![Oak at 50 seasons](gallery/oak-50.jpg)

```bash
oglc-trees-grow --species oak --seasons 50 --seed 2 --picture oak-50.jpg
```

### Oak at 70 seasons

![Oak at 70 seasons](gallery/oak-70.jpg)

```bash
oglc-trees-grow --species oak --seasons 70 --seed 2 --picture oak-70.jpg
```

### Oak at 100 seasons

![Oak at 100 seasons](gallery/oak-100.jpg)

```bash
oglc-trees-grow --species oak --seasons 100 --seed 2 --picture oak-100.jpg
```

## The year

The same sugar maple at four times of year. Time of year changes the leaves and not the tree.

### Sugar maple, spring

![Sugar maple, spring](gallery/maple-spring.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --season spring --seed 2 --picture maple-spring.jpg
```

### Sugar maple, summer

![Sugar maple, summer](gallery/maple-summer.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --season summer --seed 2 --picture maple-summer.jpg
```

### Sugar maple, autumn

![Sugar maple, autumn](gallery/maple-autumn.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --season autumn --seed 2 --picture maple-autumn.jpg
```

### Sugar maple, winter

![Sugar maple, winter](gallery/maple-winter.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --season winter --seed 2 --picture maple-winter.jpg
```

## One parameter at a time

Each row is a sugar maple (14 seasons, seed 2) with one parameter changed from the preset and everything else as it was. The middle value of each row is the preset's.

## Apical control

How strongly the leader is favoured over the side branches. Low values give a round, branching crown and high values a tall, narrow one.

### Apical control 0.35

![Apical control 0.35](gallery/apical-control-035.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set apical_control=0.35 --picture apical-control-035.jpg
```

### Apical control 0.52

![Apical control 0.52](gallery/apical-control-052.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set apical_control=0.52 --picture apical-control-052.jpg
```

### Apical control 0.7

![Apical control 0.7](gallery/apical-control-07.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set apical_control=0.7 --picture apical-control-07.jpg
```

## Branching angle

The angle between a side branch and the branch it leaves, degrees.

### Branching angle 25

![Branching angle 25](gallery/branching-angle-25.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set branching_angle=25 --picture branching-angle-25.jpg
```

### Branching angle 42

![Branching angle 42](gallery/branching-angle-42.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set branching_angle=42 --picture branching-angle-42.jpg
```

### Branching angle 70

![Branching angle 70](gallery/branching-angle-70.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set branching_angle=70 --picture branching-angle-70.jpg
```

## Tropism

A pull up (positive) or down (negative) on every shoot. Negative values droop.

### Tropism -0.3

![Tropism -0.3](gallery/tropism-m03.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set tropism=-0.3 --picture tropism-m03.jpg
```

### Tropism 0.0

![Tropism 0.0](gallery/tropism-00.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set tropism=0.0 --picture tropism-00.jpg
```

### Tropism 0.35

![Tropism 0.35](gallery/tropism-035.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set tropism=0.35 --picture tropism-035.jpg
```

## Crown limit

How far from the trunk branches may reach, metres.

### Crown limit 5

![Crown limit 5](gallery/crown-limit-5.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set crown_limit=5 --picture crown-limit-5.jpg
```

### Crown limit 8

![Crown limit 8](gallery/crown-limit-8.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set crown_limit=8 --picture crown-limit-8.jpg
```

### Crown limit 11

![Crown limit 11](gallery/crown-limit-11.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set crown_limit=11 --picture crown-limit-11.jpg
```

## Light seeking

How strongly a shoot turns toward the best-lit space near it.

### Light seeking 0.0

![Light seeking 0.0](gallery/light-seeking-00.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set light_seeking=0.0 --picture light-seeking-00.jpg
```

### Light seeking 0.9

![Light seeking 0.9](gallery/light-seeking-09.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set light_seeking=0.9 --picture light-seeking-09.jpg
```

### Light seeking 1.6

![Light seeking 1.6](gallery/light-seeking-16.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --seed 2 --set light_seeking=1.6 --picture light-seeking-16.jpg
```

## Where it grows

The site changes how a species grows without changing the species: poor ground and exposure give the stunted, crooked pine of the shield, a long wet season the tall tree of the rainforest.

### Pine on barren rock ground

![Pine on barren rock ground](gallery/pine-barren-rock.jpg)

```bash
oglc-trees-grow --species pine --soil 'barren rock' --seed 2 --picture pine-barren-rock.jpg
```

### Pine on moderate ground

![Pine on moderate ground](gallery/pine-moderate.jpg)

```bash
oglc-trees-grow --species pine --soil moderate --seed 2 --picture pine-moderate.jpg
```

### Pine on alluvial ground

![Pine on alluvial ground](gallery/pine-alluvial.jpg)

```bash
oglc-trees-grow --species pine --soil alluvial --seed 2 --picture pine-alluvial.jpg
```

### Sugar maple, Canadian Shield

![Sugar maple, Canadian Shield](gallery/maple-canadian-shield.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --region 'Canadian Shield' --seed 2 --picture maple-canadian-shield.jpg
```

### Sugar maple, Pacific Northwest

![Sugar maple, Pacific Northwest](gallery/maple-pacific-northwest.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --region 'Pacific Northwest' --seed 2 --picture maple-pacific-northwest.jpg
```

### Sugar maple, Alpine

![Sugar maple, Alpine](gallery/maple-alpine.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --region Alpine --seed 2 --picture maple-alpine.jpg
```

## A stand

Trees planted together share the light and shade each other. `--trees` plants that many on a ring, `--set` and the site apply to all of them.

### Five sugar maples, 4 m apart

![Five sugar maples, 4 m apart](gallery/stand-maples.jpg)

```bash
oglc-trees-grow --species 'sugar maple' --trees 5 --seasons 16 --seed 2 --picture stand-maples.jpg
```
