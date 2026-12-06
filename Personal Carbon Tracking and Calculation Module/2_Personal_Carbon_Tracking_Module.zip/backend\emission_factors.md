# EcoTrack - Emission Factor Documentation

Last reviewed: 3 December 2026

## 1. Purpose

This document records the emission factors used by the EcoTrack carbon
calculation engine, their units, supporting references, assumptions,
and limitations.

The factors currently in carbon_engine.py are initial fallback estimates.
A cited reference does not automatically mean that it validates the
exact numerical value currently used by EcoTrack.

## 2. Current emission factors

### Transport

| Activity | Existing code factor | Unit | Verification status |
|---|---:|---|---|
| Petrol car | 0.192 | kg CO2e/km | Needs vehicle and fuel assumptions |
| Diesel car | 0.170 | kg CO2e/km | Needs vehicle and fuel assumptions |
| Bus (intracity) | 0.015161 | kg CO2/passenger-km | Provisional historical India-specific factor; not applicable to BRTS or intercity buses without further verification |
| Train (non-suburban) | 0.007837 | kg CO2/passenger-km | Provisional India-specific factor based on FY 2014-15 data |
| Flight (domestic) | 0.121 | kg CO2/passenger-km | Provisional historical India-specific factor; international flights pending verification |
| Walking/cycling | 0.000 | kg CO2e/km | Operational-use estimate; lifecycle impacts excluded |

Important:
Transport factors must distinguish vehicle-kilometres from passenger-
kilometres. A bus travelling one kilometre and one passenger travelling
one kilometre are not equivalent measurement boundaries.

India GHG Program publishes India-specific transport methodologies and
technical papers. These should be checked before finalising the transport
factors.

References:
- India GHG Program - Transport Emission Factors:
  https://indiaghgp.org/node/218
- India GHG Program - Road Transport Emission Factors:
  https://indiaghgp.org/node/234
- India-specific Road Transport Technical Paper:
  https://indiaghgp.org/sites/default/files/Road%20Transport%20Technical%20Paper.pdf

## 3. Food

| Activity | Existing code factor | Unit | Verification status |
|---|---:|---|---|
| Beef | 6.5 | kg CO2e/meal | Serving size required |
| Chicken | 1.5 | kg CO2e/meal | Serving size required |
| Vegetarian | 1.2 | kg CO2e/meal | Meal composition required |
| Vegan | 0.8 | kg CO2e/meal | Meal composition required |
| Dairy-based | 0.8 | kg CO2e/meal | Dairy quantity and meal composition required |

Food emissions vary according to ingredients, production methods,
serving sizes, processing, transport, and supply-chain boundaries.

Poore and Nemecek (2018) provide global food-system greenhouse-gas
estimates per kilogram of food, not per meal.

Examples from the research include:
- Beef (beef herd): approximately 99.5 kg CO2e/kg.
- Poultry meat: approximately 9.9 kg CO2e/kg.
- Milk: approximately 3.15 kg CO2e/kg.
- Other vegetables: approximately 0.53 kg CO2e/kg.

These figures cannot be directly treated as meal-based factors.
Proposed serving sizes and meal compositions are documented in
Section 15. They are not yet approved or applied to the existing
Python food factors.

References:
- Poore, J. and Nemecek, T. (2018).
  Reducing food's environmental impacts through producers and consumers.
  Science, 360(6392), 987-992.
  DOI: https://doi.org/10.1126/science.aaq0216
- Our World in Data - Food emissions:
  https://ourworldindata.org/grapher/ghg-per-kg-poore

## 4. Energy

| Activity | Existing code factor | Unit | Verification status |
|---|---:|---|---|
| Electricity | 0.675 | kg CO2/kWh | Supported by CEA Version 22.0 for FY 2025-26 |
| LPG | 3.0 | kg CO2/kg | Supported by IPCC default factor and calorific value assumptions |

### Electricity

The Central Electricity Authority (CEA), Government of India,
publishes the CO2 Baseline Database for the Indian Power Sector.

CEA Version 22.0 reports a weighted-average grid emission factor
of 0.675 tonnes CO2/MWh for FY 2025-26.

Conversion:

0.675 tonnes CO2/MWh = 0.675 kg CO2/kWh

EcoTrack currently uses 0.675 kg CO2/kWh.

This factor is specific to the stated financial year. The application
should record the factor year and update it when a newer applicable
CEA value is selected.

Reference:
https://cea.nic.in/cdm-co2-baseline-view?lang=en&mappingId=234

### LPG

The IPCC 2006 Guidelines, Volume 2, provide a default LPG CO2
emission factor of 63.1 kg CO2/GJ.

Using a net calorific value assumption of 47.3 MJ/kg:

63.1 x 47.3 / 1000 = approximately 2.985 kg CO2/kg LPG

Rounded value:

3.0 kg CO2/kg LPG

EcoTrack's current LPG factor is consistent with this calculation.
This represents direct combustion CO2, not the complete lifecycle
emissions of LPG.

Reference:
- IPCC 2006 Guidelines, Volume 2, Chapter 2:
  https://archive.ipcc-nggip.iges.or.jp/public/2006gl/pdf/2_Volume2/V2_2_Ch2_Stationary_Combustion.pdf

## 5. Calculation method

EcoTrack uses the following calculation:

Estimated emissions = Activity amount x Emission factor

Examples:

Petrol car:
15 km x 0.192 kg CO2e/km = 2.88 kg CO2e

Electricity:
3 kWh x 0.675 kg CO2/kWh = 2.025 kg CO2

LPG:
2 kg x 3.0 kg CO2/kg = 6.0 kg CO2

The application rounds calculated results to two decimal places.

## 6. Units and terminology

- kg CO2: kilograms of carbon dioxide.
- kg CO2e: kilograms of carbon dioxide equivalent, accounting for
  other greenhouse gases using their global warming potentials.
- km: kilometres travelled.
- meals: number of meals recorded.
- kWh: kilowatt-hours of electricity consumed.
- kg: kilograms of LPG consumed.

CO2 and CO2e must not be used interchangeably. Each factor should
retain its own documented emissions basis.

## 7. Assumptions and limitations

1. Current factors are fallback estimates, not exact measurements.
2. Food factors require defined serving sizes and ingredient assumptions.
3. Transport factors require clearly defined vehicle or passenger
   measurement boundaries.
4. Electricity factors are dependent on the reporting year.
5. LPG calculations represent direct combustion CO2.
6. Walking and cycling are assigned zero operational emissions;
   lifecycle impacts are excluded.
7. Results are estimates and may differ from actual emissions.

## 8. Verification status

| Category | Status |
|---|---|
| Petrol and diesel | Further verification required |
| Bus and train | Passenger-kilometre factors documented; historical and provisional |
| Flight | Domestic factor provisional; international factor pending verification |
| Walking/cycling | Operational boundary documented |
| Food | Provisional reference servings documented; global averages, not India-specific |
| Electricity | CEA factor supported for FY 2025-26 |
| LPG | IPCC-based calculation supported |

## 9. Future improvements

- Verify every transport factor against an appropriate India-specific source.
- Review and approve the proposed meal portions and food compositions with the team.
- Store emission-factor sources and reporting years in configuration.
- Update electricity factors when new CEA data becomes applicable.
- Clearly communicate estimated emissions to users.
- Maintain a record whenever an emission factor is changed.

---
EcoTrack - Carbon Footprint Tracking Application

## 10. Transport Factor Research Review

Research review date: 3 December 2026.

### 10.1 Petrol and diesel cars

The India GHG Program's 2015 India Specific Road Transport Emission
Factors technical paper provides category-specific passenger-car
emission factors.

Published gasoline car values range approximately from 0.103 to
0.267 kg CO2/km before the stated uplift factor.

Published diesel car values range approximately from 0.105 to
0.269 kg CO2/km before the stated uplift factor.

The report applies an 8% uplift factor to account for differences
between declared fuel efficiency and actual operating conditions.

EcoTrack currently uses:
- Petrol: 0.192 kg CO2e/km
- Diesel: 0.170 kg CO2e/km

These values fall within the broad published category ranges, but
the report does not establish them as universal average-car factors.
The current values therefore remain provisional.

Reference:
India GHG Program (2015), India Specific Road Transport Emission Factors.
https://indiaghgp.org/sites/default/files/Road%20Transport%20Technical%20Paper.pdf

### 10.2 Bus

The India GHG Program technical paper reports an intracity bus
emission factor of 0.015161 kg CO2 per passenger-kilometre.

The report states that this value is not applicable to BRTS or
intercity buses because passenger loading and passenger-kilometres
differ.

Decision for EcoTrack:
Use 0.015161 kg CO2 per passenger-kilometre as the provisional
intracity bus factor. The user's entered journey distance represents
their own passenger distance, so no additional occupancy division
is required.

The previous 0.089 kg CO2e/km factor is not retained because its
measurement basis has not been verified.

Do not apply this factor to BRTS or intercity buses without a
suitable verified factor.
Reference:
India GHG Program (2015), India Specific Road Transport Emission Factors,
section 5.4.1.
https://indiaghgp.org/sites/default/files/Road%20Transport%20Technical%20Paper.pdf

### 10.3 Train

The India GHG Program's India Specific Rail Transport Emission
Factors report gives the following passenger-transport values:

- Non-suburban rail: 0.007837 kg CO2/passenger-km.
- Suburban rail: 0.007976 kg CO2/passenger-km.

These values are based on Indian Railways data for FY 2014-15.

Decision for EcoTrack:
Use 0.007837 kg CO2 per passenger-kilometre as the provisional
default for non-suburban train journeys.

The user's entered journey distance represents their own passenger
distance, so no additional occupancy division is required.

The suburban rail factor (0.007976 kg CO2/passenger-km) is not
used as the default. It may be added as a separate category later.

The previous 0.040 kg CO2e/km factor is not retained because its
measurement basis has not been verified.

These published factors are based on FY 2014-15 data and represent
CO2 rather than necessarily complete lifecycle CO2e emissions.
Reference:
India GHG Program (2015), India Specific Rail Transport Emission
Factors for Passenger Travel and Material Transport.
https://indiaghgp.org/sites/default/files/Rail%20Transport%20Emission.pdf

### 10.4 Flight

The India GHG Program's 2015 India Specific Air Transport Emission
Factors report estimates 0.121 kg CO2/passenger-km for domestic
passenger air transport.

The report is based on historical Indian aviation data and does
not apply to international flights.

Decision for EcoTrack:

Domestic flights:
Use 0.121 kg CO2 per passenger-kilometre as a provisional
historical India-specific factor.

International flights:
The emission factor is pending verification. Do not use the
domestic factor for international journeys.

Keep one flight option in the current user interface. The
application must distinguish domestic and international flights
before calculating emissions.

The domestic factor represents direct CO2, not necessarily
complete lifecycle CO2e or aviation's non-CO2 climate effects.

The previous 0.229 kg CO2e/km factor is not retained because
its measurement basis has not been verified.
Reference:
India GHG Program (2015), India Specific Air Transport Emission
Factors for Passenger Travel and Material Transport.
https://shaktifoundation.in/wp-content/uploads/2017/06/WRI-2015-India-Specific-Air-Transport-Emission-Factors.pdf

### 10.5 Walking and cycling

EcoTrack assigns zero operational emissions to walking and cycling.
This is an operational-use assumption. Equipment manufacturing,
food-related emissions, and infrastructure lifecycle emissions
are outside this calculation boundary.

### 10.6 Transport review conclusion

The existing transport factors have not all been independently
validated.

Before finalising the calculation engine:
1. Retain equal sharing of petrol and diesel car emissions among
   all occupants, including the user.
2. Collect the number of occupants for car journeys.
3. Distinguish domestic and international flights.
4. Do not calculate international flights until a suitable factor
   has been verified.
5. Keep CO2 and CO2e measurement boundaries clearly labelled.
6. Record the reporting year and sources for selected factors.
7. Obtain team approval before changing the Python input contract
   or applying proposed food factors.

The current Python emission factors remain unchanged until the
required input changes and factor assumptions are approved.

## 11. Revised Food Calculation Review

The following estimates supersede the earlier preliminary meal
calculations. They use ingredient-level global-average factors
from Poore and Nemecek (2018), as published by Our World in Data.

Standard ingredient quantities:
- Rice: 100 g
- Lentils: 30 g
- Vegetables: 100 g
- Beef: 100 g
- Chicken: 90 g
- Curd: 100 g

Revised preliminary estimates:
- Beef meal: approximately 10.50 kg CO2e
- Chicken meal: approximately 1.44 kg CO2e
- Vegetarian meal with curd: approximately 0.87 kg CO2e
- Vegan meal: approximately 0.55 kg CO2e
- Dairy meal: one general provisional dairy factor.

These estimates exclude cooking energy, oil, spices and food waste.

Important limitations:
- Factors are global averages, not India-specific measurements.
- The beef factor requires review for Indian applicability.
- The dairy-based factor remains provisional.
- These estimates are not yet approved for production use.

The existing carbon_engine.py factors remain unchanged.




## 12. Final Dairy Category Decision

EcoTrack will retain one general food activity category named
"dairy".

A separate paneer-specific emission factor is not required for
the current project scope.

Implementation decision:
- Keep dairy as one activity type.
- Do not introduce separate milk, curd or paneer profiles.
- Retain the existing code factor of 0.8 kg CO2e per meal
  provisionally.
- Document that actual dairy emissions vary with meal
  composition and serving size.
- The general dairy factor still requires validation before
  being described as scientifically verified.

The earlier paneer-specific investigation is closed for the
current project scope.




## 13. Food Calculation Breakdown

Common base meal:
- Rice: 0.100 kg x 4.45 = 0.4450 kg CO2e
- Lentils: 0.030 kg x 1.79 = 0.0537 kg CO2e
- Vegetables: 0.100 kg x 0.53 = 0.0530 kg CO2e

Common base total: 0.5517 kg CO2e

Meal calculations:
- Beef: 0.5517 + (0.100 x 99.48) = 10.50 kg CO2e
- Chicken: 0.5517 + (0.090 x 9.87) = 1.44 kg CO2e
- Vegetarian with curd: 0.5517 + (0.100 x 3.15) = 0.87 kg CO2e
- Vegan: 0.5517 = 0.55 kg CO2e

Dairy:
- Existing provisional fallback: 0.80 kg CO2e/meal.
- This value has not been independently verified.

All meal calculations are preliminary global-average estimates.
They are not verified India-specific meal footprints.


## 14. Final Car Emission Calculation Basis

EcoTrack is an individual carbon-footprint tracking application.

For petrol and diesel car journeys, emissions will be allocated
among the people travelling in the vehicle.

Formula:

Personal emissions =
(distance in km x vehicle emission factor)
/
number of occupants

The occupant count includes the user.

Example:
- Distance: 20 km
- Petrol factor: 0.192 kg CO2e/vehicle-km
- Occupants: 4
- Total vehicle emissions: 3.84 kg CO2e
- Personal emissions: 0.96 kg CO2e

The application must collect the number of occupants for car
journeys. The occupant count must be at least one.

This calculation assumes emissions are shared equally among
all occupants.

The existing Python calculation function will be updated only
after the revised input contract is agreed with the team.








## 15. Proposed Food Emission Factors

EcoTrack will use simple meal logging. Users enter the number of
meals rather than individual ingredient quantities.

The following reference serving assumptions are used for
provisional calculations:

| Ingredient | Reference quantity | Factor (kg CO2e/kg) |
|---|---:|---:|
| Dry rice | 100 g | 4.45 |
| Dry pulses | 30 g | 1.79 |
| Vegetables | 100 g | 0.53 |
| Beef | 100 g | 99.48 |
| Chicken | 90 g | 9.87 |

Proposed meal estimates:

| Meal category | Proposed factor (kg CO2e/meal) |
|---|---:|
| Beef | 10.50 |
| Chicken | 1.44 |
| Vegetarian with curd | 0.87 |
| Vegan | 0.55 |
| Dairy-based | 0.80 |

Calculation assumptions:

- Beef meal: common rice, pulses and vegetables base plus 100 g beef.
- Chicken meal: common base plus 90 g chicken.
- Vegetarian-with-curd meal: common base plus 100 g curd, using the milk
  factor as an approximation.
- Vegan meal: common base without dairy.
- Dairy-based meal: existing provisional estimate retained because
  a defensible reference meal composition has not yet been defined.

These are global-average lifecycle estimates based on published
food emission data, not verified India-specific meal footprints.

The proposed factors are for documentation and review only.
The existing Python factors must not be changed until the team
approves the assumptions.















