from supabase_client import supabase


approved_requirements = [
    {
        "name": "Actuators and Motors",
        "spend": "high",
        "reason": "Electric motors and actuators generate the controlled physical movement required by robotic joints and mechanisms.",
    },
    {
        "name": "Precision Gearboxes",
        "spend": "high",
        "reason": "Precision gearboxes increase torque and provide the accuracy and repeatability required for robotic motion.",
    },
    {
        "name": "Sensors and Perception Hardware",
        "spend": "high",
        "reason": "Cameras, LiDAR, inertial units, and force sensors allow robots to observe their environment and measure their internal state.",
    },
    {
        "name": "Embedded Compute and Controllers",
        "spend": "high",
        "reason": "Processors, microcontrollers, and controller hardware execute real-time control loops and process sensor data onboard.",
    },
    {
        "name": "Battery Systems",
        "spend": "medium",
        "reason": "Battery packs and battery-management systems provide the energy required for mobile and untethered robots.",
    },
    {
        "name": "Power Electronics",
        "spend": "medium",
        "reason": "Power electronics distribute and regulate electricity for motors, controllers, sensors, and other robotic subsystems.",
    },
    {
        "name": "Mechanical Components and Chassis",
        "spend": "medium",
        "reason": "Frames, bearings, joints, machined parts, and chassis components form the physical structure of a robot.",
    },
    {
        "name": "Simulation and Control Software",
        "spend": "medium",
        "reason": "Simulation and control software help engineers design, test, validate, and operate robotic systems.",
    },
    {
        "name": "Industrial Networking and Connectivity",
        "spend": "low",
        "reason": "Networking hardware, cabling, and wireless systems connect robot subsystems and support fleet coordination.",
    },
]


def get_or_create_category(name):
    existing_response = (
        supabase
        .table("categories")
        .select("id")
        .ilike("name", name)
        .execute()
    )

    if existing_response.data:
        return existing_response.data[0]["id"]

    new_response = (
        supabase
        .table("categories")
        .insert({"name": name})
        .execute()
    )

    return new_response.data[0]["id"]


def main():
    robotics_id= get_or_create_category("Robotics")

    for requirement in approved_requirements:
        child_id = get_or_create_category(requirement["name"])

        link_response = (
            supabase
            .table("category_links")
            .select("parent_id")
            .eq("parent_id", robotics_id)
            .eq("child_id", child_id)
            .execute()
        )

        if not link_response.data:
            (
                supabase
                .table("category_links")
                .insert({
                    "parent_id": robotics_id,
                    "child_id": child_id,
                    "spend": requirement["spend"],
                    "reason": requirement["reason"]
                })
                .execute()
            )

        print(f"Saved: {requirement['name']}")



if __name__ == "__main__":
    main()